"""The life of a record, as `docs/specs/pachinko.allium` tells it, over HTTP.

Nothing reads the discards and the dead letters, so a shed version shows here only by its
absence. The groups with lapses wait for them by asking, never by sleeping for a fixed
time, and each of their tests has a program and leases of its own.
"""

import time
import unittest

from api import Json, b64, row
from case import CLOCK_SLACK_MS, FreshCase, ServedCase
from program import poll

LEASE_TTL_MS = 1000
LAPSE_S = 10.0  # how long a test waits for a lapse before it gives up
LATE_MS = 2000  # for a busy machine, on top of the time at which a lease must lapse
SHORT_LEASES = ("--lease-ttl-ms", str(LEASE_TTL_MS), "--sweep-ms", "20")


def keys(batch: Json) -> list[tuple[str, int]]:
    return [(record["record_key"], record["rank"]) for record in batch["records"]]


class Life(ServedCase):
    """Without a lapse: leases last the default five minutes."""

    def pull(self, consumer: str | None = None, limit: int = 100) -> Json:
        return self.batch(self.api.pull(consumer or self.consumer, limit))

    def release(self, batch: Json, consumer: str | None = None) -> str:
        body = self.json(self.api.release(batch["lease_id"], consumer or self.consumer))
        return body["pocket"]

    def test_the_whole_life_of_a_record(self) -> None:
        self.assert_outcome(self.api.put(self.pocket, "k", 1, b"one"), "created")
        self.assert_outcome(self.api.put(self.pocket, "k", 3, b"three"), "superseded")
        self.assert_outcome(self.api.put(self.pocket, "k", 2, b"two"), "stale")
        first = self.pull()
        self.assertEqual(
            first["records"], [{"record_key": "k", "rank": 3, "payload": b64(b"three")}]
        )
        self.assert_outcome(self.api.put(self.pocket, "k", 4, b"four"), "superseded")
        self.assert_outcome(self.api.put(self.pocket, "k", 5, b"five"), "superseded")
        self.assertEqual(self.pull()["records"], [])  # The newer one waits behind it.
        self.api.ack(first["lease_id"], self.consumer, self.pocket, "k")
        self.assertEqual(self.release(first), "queued")
        second = self.pull()
        self.assertEqual(
            second["records"], [{"record_key": "k", "rank": 5, "payload": b64(b"five")}]
        )
        self.api.nack(second["lease_id"], self.consumer, self.pocket, "k")
        self.assertEqual(self.release(second), "idle")
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")
        self.assert_outcome(self.api.put(self.pocket, "k", 6), "new_key")
        self.assertEqual(keys(self.pull()), [("k", 6)])

    def test_the_held_set_does_not_change_under_the_consumer(self) -> None:
        self.api.publish(row(self.pocket, "a", 1, b"a1"), row(self.pocket, "b", 1, b"b1"))
        batch = self.pull()
        self.api.ack(batch["lease_id"], self.consumer, self.pocket, "a")
        self.api.publish(
            row(self.pocket, "a", 2, b"a2"),
            row(self.pocket, "b", 2, b"b2"),
            row(self.pocket, "b", 3, b"b3"),
            row(self.pocket, "c", 1, b"c1"),
        )
        self.assertEqual(
            self.held(self.api.lease(self.consumer))["records"],
            [
                {"record_key": "a", "rank": 1, "payload": b64(b"a1"), "mark": "acked"},
                {"record_key": "b", "rank": 1, "payload": b64(b"b1"), "mark": "unsettled"},
            ],
        )
        self.assertEqual(keys(self.pull()), [("c", 1)])

    def test_each_mark_decides_what_a_release_leaves(self) -> None:
        """EndHoldResult: unsettled, acked and nacked, each with and without a newer
        version behind it."""
        names = ("unsettled", "acked", "nacked")
        self.api.publish(
            *(row(self.pocket, f"{name}-{kind}", 1) for name in names for kind in ("old", "new"))
        )
        batch = self.pull()
        for name, mark in (("acked", self.api.ack), ("nacked", self.api.nack)):
            for kind in ("old", "new"):
                self.expiry(mark(batch["lease_id"], self.consumer, self.pocket, f"{name}-{kind}"))
        self.api.publish(row(self.pocket, "late", 1))
        # The newer versions arrive in the reverse order of the held ones.
        for name in reversed(names):
            self.api.put(self.pocket, f"{name}-new", 2)
        self.assertEqual(self.release(batch), "queued")
        # Unsettled records keep their places. Behind an ack or a nack, a newer version
        # is a new arrival.
        self.assertEqual(
            keys(self.pull()),
            [
                ("unsettled-old", 1),
                ("unsettled-new", 2),
                ("late", 1),
                ("nacked-new", 2),
                ("acked-new", 2),
            ],
        )

    def test_a_newer_version_waits_at_the_place_of_the_first_arrival(self) -> None:
        self.api.put(self.pocket, "k", 1)
        batch = self.pull()
        self.api.ack(batch["lease_id"], self.consumer, self.pocket, "k")
        self.api.put(self.pocket, "k", 2)
        self.api.put(self.pocket, "late", 1)
        self.api.put(self.pocket, "k", 3)
        self.release(batch)
        self.assertEqual(keys(self.pull()), [("k", 3), ("late", 1)])

    def test_a_superseded_record_keeps_its_place(self) -> None:
        self.api.publish(
            row(self.pocket, "a", 1), row(self.pocket, "b", 1), row(self.pocket, "a", 2)
        )
        self.assertEqual(keys(self.pull()), [("a", 2), ("b", 1)])

    def test_pockets_go_out_oldest_first_and_a_released_one_goes_to_the_back(self) -> None:
        for name in "xyz":
            self.api.put(f"{self.pocket}/{name}", "k", 1)
        first = self.pull("one")
        self.assertEqual(first["pocket_key"], f"{self.pocket}/x")
        self.assertEqual(self.release(first, "one"), "queued")
        order = [self.pull(name)["pocket_key"] for name in ("two", "three", "four")]
        self.assertEqual(order, [f"{self.pocket}/{name}" for name in "yzx"])

    def test_a_held_pocket_goes_to_nobody_else(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        batch = self.pull("owner", 1)
        self.assert_outcome(self.api.pull("another"), "no_pocket")
        self.api.ack(batch["lease_id"], "owner", self.pocket, "a")
        self.assert_outcome(self.api.pull("another"), "no_pocket")
        self.release(batch, "owner")
        self.assertEqual(keys(self.pull("another")), [("b", 1)])

    def test_a_pocket_remembers_the_rank_of_every_key_that_left(self) -> None:
        """However many there are (NeverRefusedForCapacity)."""
        count = 300
        rows = [row(self.pocket, f"k{number}", 5) for number in range(count)]
        self.assertEqual(self.api.publish(*rows).status, 200)
        for _ in range(count // 100):
            batch = self.pull()
            for key, _ in keys(batch):
                self.expiry(self.api.ack(batch["lease_id"], self.consumer, self.pocket, key))
        self.assertEqual(self.release(batch), "idle")
        self.assert_json(self.api.publish(*rows), {"outcomes": ["equal_rank"] * count})
        lower = [row(self.pocket, f"k{number}", 4) for number in range(count)]
        self.assert_json(self.api.publish(*lower), {"outcomes": ["stale"] * count})
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_lease_ids_rise(self) -> None:
        self.api.put(self.pocket, "k", 1)
        ids = []
        for _ in range(50):
            batch = self.pull()
            ids.append(batch["lease_id"])
            self.release(batch)
        self.assertEqual(ids, sorted(set(ids)))


class LapseCase(FreshCase):
    """Leases of one second. The sweep comes every 20 ms."""

    flags = (*SHORT_LEASES, "--max-consecutive-expiries", "2")

    def pull(self, consumer: str = "c", limit: int = 100) -> Json:
        return self.batch(self.api.pull(consumer, limit))

    def wait_for_lapse(self, expires_at: int, consumer: str = "c") -> None:
        """Wait until the lease is gone: not before it expires, and then at once."""
        gone = poll(lambda: self.api.lease(consumer).status == 204, LAPSE_S)
        self.assertTrue(gone, "the lease did not lapse")
        now_ms = time.time() * 1000
        self.assertGreaterEqual(now_ms, expires_at - CLOCK_SLACK_MS)
        self.assertLess(now_ms, expires_at + LATE_MS)

    def lapse(self, consumer: str = "c") -> Json:
        """Pull, and let the lease lapse without a word."""
        batch = self.pull(consumer)
        self.wait_for_lapse(batch["expires_at"], consumer)
        return batch

    def assert_parked(self) -> None:
        self.assert_outcome(self.api.pull("c"), "no_pocket")


class Lapses(LapseCase):
    def test_an_unsettled_record_comes_back_at_once_and_at_the_front(self) -> None:
        self.api.put("first", "k", 1, b"same")
        self.api.put("second", "k", 1)
        before = self.lapse()
        for action in (self.api.renew, self.api.release):
            self.assert_refused(action(before["lease_id"], "c"), 409, "lease_not_active")
        for mark in (self.api.ack, self.api.nack):
            reply = mark(before["lease_id"], "c", "first", "k")
            self.assert_refused(reply, 409, "lease_not_active")
        after = self.pull("d")
        self.assertEqual((after["pocket_key"], after["records"]), ("first", before["records"]))
        self.assertGreater(after["lease_id"], before["lease_id"])

    def test_two_lapsed_pockets_keep_their_order_whichever_lapses_first(self) -> None:
        for pocket in ("first", "second"):
            self.api.put(pocket, "k", 1)
        first, second = self.pull("c"), self.pull("d")
        time.sleep(0.2)
        later = self.expiry(self.api.renew(first["lease_id"], "c"))
        self.assertGreater(later, second["expires_at"])
        self.wait_for_lapse(second["expires_at"], "d")
        self.wait_for_lapse(later, "c")
        order = [self.pull(consumer)["pocket_key"] for consumer in ("e", "f")]
        self.assertEqual(order, ["first", "second"])

    def test_marks_and_newer_versions_stand_after_a_lapse(self) -> None:
        names = ("acked", "nacked", "unsettled", "acked-new", "unsettled-new")
        self.api.publish(*(row("p", name, 1) for name in names))
        lease = self.pull()["lease_id"]
        self.expiry(self.api.ack(lease, "c", "p", "acked"))
        self.expiry(self.api.ack(lease, "c", "p", "acked-new"))
        expires_at = self.expiry(self.api.nack(lease, "c", "p", "nacked"))
        self.api.publish(row("p", "acked-new", 2), row("p", "unsettled-new", 2))
        self.wait_for_lapse(expires_at)
        self.assertEqual(
            keys(self.pull()), [("unsettled", 1), ("unsettled-new", 2), ("acked-new", 2)]
        )
        self.assert_outcome(self.api.put("p", "acked", 2), "new_key")
        self.assert_refused(self.api.put("p", "nacked", 1), 409, "equal_rank")

    def test_a_pocket_whose_records_were_all_marked_goes_idle(self) -> None:
        self.api.put("p", "k", 1)
        lease = self.pull()["lease_id"]
        self.wait_for_lapse(self.expiry(self.api.ack(lease, "c", "p", "k")))
        self.assert_outcome(self.api.pull("c"), "no_pocket")
        self.assert_refused(self.api.put("p", "k", 1), 409, "equal_rank")  # Remembered.
        self.assert_outcome(self.api.put("p", "k", 2), "new_key")
        self.assertEqual(keys(self.pull()), [("k", 2)])

    def test_a_trace_context_stays_with_its_version(self) -> None:
        """Behind a held version, and when it goes out again after a lapse."""
        trace = {"traceparent": "of the second"}
        self.api.put("p", "k", 1)
        lease = self.pull()["lease_id"]
        self.api.put("p", "k", 2, b"", trace)
        self.assertEqual(self.api.release(lease, "c").status, 200)
        expected = {"record_key": "k", "rank": 2, "payload": "", "trace_context": trace}
        self.assertEqual(self.lapse()["records"], [expected])
        self.assertEqual(self.pull()["records"], [expected])


class SlowTicks(LapseCase):
    """A tick every three seconds, so that two leases fall due before the same one."""

    flags = ("--lease-ttl-ms", "300", "--sweep-ms", "3000")

    def test_one_tick_lapses_every_lease_that_is_due(self) -> None:
        """A tick can fall between the ends of the two leases, and then ends one rightly.
        Such a round does not count. The next one begins just after a tick, so it does."""
        self.assertTrue(any(self._both_lapse(number) for number in range(3)), "no round counted")

    def _both_lapse(self, number: int) -> bool:
        """Whether the tick came when both were due. Fails if it then ended only one."""
        consumers = (f"first-{number}", f"second-{number}")
        for consumer in consumers:
            self.api.put(f"pocket-{consumer}", "k", 1)
        both_due_ms = max(self.pull(consumer)["expires_at"] for consumer in consumers)
        seen_ms = [0.0]  # when the first lease was last seen to be held

        def first_has_lapsed() -> bool:
            now_ms = time.time() * 1000
            if self.api.lease(consumers[0]).status == 204:
                return True
            seen_ms[0] = now_ms
            return False

        self.assertTrue(poll(first_has_lapsed, LAPSE_S), "the lease did not lapse")
        second = self.api.lease(consumers[1])
        if seen_ms[0] < both_due_ms + CLOCK_SLACK_MS:
            return False
        self.assert_empty(second, 204)
        return True


class LeaseExtensions(LapseCase):
    flags = ("--lease-ttl-ms", "2000", "--sweep-ms", "20")

    def test_pull_ack_nack_and_renew_keep_a_lease_alive(self) -> None:
        self.api.publish(row("p", "a", 1), row("p", "b", 1))
        first = self.pull()
        lease, expires_at = first["lease_id"], first["expires_at"]
        actions = [
            lambda: self.expiry(self.api.renew(lease, "c")),
            lambda: self.expiry(self.api.ack(lease, "c", "p", "a")),
            lambda: self.expiry(self.api.nack(lease, "c", "p", "b")),
            lambda: self.pull()["expires_at"],
            lambda: self.pull(limit=0)["expires_at"],
        ]
        for action in actions:
            time.sleep(0.5)
            later = action()
            self.assertGreater(later, expires_at)
            expires_at = later
        # More than two seconds have passed: without the actions it would have lapsed.
        held = self.held(self.api.lease("c"))
        self.assertEqual((held["lease_id"], held["expires_at"]), (lease, expires_at))
        self.wait_for_lapse(expires_at)

    def test_refused_actions_do_not_keep_a_lease_alive(self) -> None:
        self.api.put("p", "k", 1)
        batch = self.pull()
        for _ in range(4):
            time.sleep(0.1)
            self.assert_refused(
                self.api.ack(batch["lease_id"], "c", "p", "nothing"), 404, "record_not_held"
            )
            self.assert_refused(self.api.renew(batch["lease_id"], "d"), 403, "lease_not_yours")
        self.assertEqual(self.held(self.api.lease("c"))["expires_at"], batch["expires_at"])
        self.wait_for_lapse(batch["expires_at"])


class Parking(LapseCase):
    """Two lapses in a row park a pocket."""

    def test_a_parked_pocket_waits_for_a_publish_that_adds_or_raises(self) -> None:
        self.api.publish(row("p", "a", 5), row("p", "b", 5))
        self.lapse("c")
        self.lapse("d")  # The count belongs to the pocket, not to the consumer.
        self.assert_parked()
        self.assert_outcome(self.api.put("p", "a", 4), "stale")
        self.assert_parked()
        self.assert_refused(self.api.put("p", "a", 5), 409, "equal_rank")
        self.assert_parked()
        self.assert_outcome(self.api.put("p", "a", 6), "superseded")
        self.assertEqual(keys(self.pull()), [("a", 6), ("b", 5)])

    def test_a_new_key_revives_a_parked_pocket_which_then_counts_anew(self) -> None:
        self.api.put("p", "a", 1)
        self.lapse()
        self.lapse()
        self.assert_parked()
        self.assert_outcome(self.api.put("p", "b", 1), "new_key")
        self.lapse()
        self.assertEqual(keys(self.lapse()), [("a", 1), ("b", 1)])
        self.assert_parked()

    def test_marks_stand_when_a_lapse_parks(self) -> None:
        """With a limit of one, even a lease with a mark parks its pocket."""
        self.service.discard()
        self.start(*SHORT_LEASES, "--max-consecutive-expiries", "1")
        self.api.publish(row("p", "a", 1), row("p", "b", 1), row("p", "c", 1))
        lease = self.pull()["lease_id"]
        self.api.ack(lease, "c", "p", "a")
        self.wait_for_lapse(self.expiry(self.api.nack(lease, "c", "p", "b")))
        self.assert_parked()
        self.assert_outcome(self.api.put("p", "d", 1), "new_key")
        self.assertEqual(keys(self.pull()), [("c", 1), ("d", 1)])


class LapseCounts(LapseCase):
    """What starts the count of lapses anew, and what does not."""

    def setUp(self) -> None:
        super().setUp()
        self.api.publish(row("p", "a", 1), row("p", "b", 1))
        self.lapse()  # One of two.

    def test_an_ack_starts_the_count_anew(self) -> None:
        self.assert_mark_starts_anew("ack")

    def test_a_nack_starts_the_count_anew(self) -> None:
        self.assert_mark_starts_anew("nack")

    def assert_mark_starts_anew(self, mark: str) -> None:
        lease = self.pull()["lease_id"]
        settle = self.api.ack if mark == "ack" else self.api.nack
        self.wait_for_lapse(self.expiry(settle(lease, "c", "p", "a")))
        self.assertEqual(keys(self.lapse()), [("b", 1)])  # Not parked: one of two again.
        self.assert_parked()

    def test_a_release_starts_the_count_anew(self) -> None:
        lease = self.pull()["lease_id"]
        self.assertEqual(self.json(self.api.release(lease, "c"))["pocket"], "queued")
        self.lapse()
        self.lapse()
        self.assert_parked()

    def test_a_pull_or_a_renewal_does_not(self) -> None:
        lease = self.pull(limit=1)["lease_id"]
        self.pull(limit=1)
        self.wait_for_lapse(self.expiry(self.api.renew(lease, "c")))
        self.assert_parked()

    def test_a_publish_to_a_pocket_in_line_does_not(self) -> None:
        self.assert_outcome(self.api.put("p", "c", 1), "new_key")
        self.lapse()
        self.assert_parked()


if __name__ == "__main__":
    unittest.main()
