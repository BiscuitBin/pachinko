"""Several publishers and consumers at once, and the recorded history of what they saw.

No lease lapses here: leases last five minutes. What the history must show is in
`history.py`, and `test_history.py` shows that it finds each fault.
"""

import random
import threading
import time
import unittest
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor

from api import Api, b64, row
from case import ServedCase
from history import Publish, Pull, Release, Settle, faults
from wire import Reply

POCKETS = ("alpha", "beta", "gamma/one", "gamma/two")
KEYS = ("k1", "k2", "k3")
PUBLISHERS = 3
PUBLISHES_EACH = 150
HIGHEST_RANK = 120  # Low enough that publishers often meet at one rank.
OWN_IDS = ("ann", "ben", "cleo")
SHARED_ID = "shared"  # used by several consumers at once
SHARERS = 3


class Consumers(ServedCase):
    def setUp(self) -> None:
        super().setUp()
        # Appending to a list is atomic, and each list is read after all threads ended.
        self.pulls: list[Pull] = []
        self.settles: list[Settle] = []
        self.releases: list[Release] = []
        self.publishes: list[Publish] = []
        self.published = threading.Event()

    def test_several_consumers_and_publishers_at_once(self) -> None:
        workers: list[Callable[[Api], None]] = []
        for number, name in enumerate([*OWN_IDS, *[SHARED_ID] * SHARERS]):
            workers.append(self._consumer(name, random.Random(100 + number)))
        publishers = [self._publisher(number) for number in range(PUBLISHERS)]
        with ThreadPoolExecutor(len(workers) + len(publishers)) as pool:
            consuming = [pool.submit(self._with_connection, worker) for worker in workers]
            publishing = [pool.submit(self._with_connection, worker) for worker in publishers]
            try:
                for future in publishing:
                    future.result()
            finally:
                self.published.set()
            for future in consuming:
                future.result()

        self.assertEqual(faults(self.pulls, self.settles, self.releases, self.publishes), [])
        self._assert_it_was_a_race()

    def _assert_it_was_a_race(self) -> None:
        """A run in which nothing met anything would prove little."""
        outcomes = {publish.outcome for publish in self.publishes}
        self.assertLessEqual({"created", "superseded", "stale", "equal_rank"}, outcomes)
        self.assertEqual(len(self.publishes), PUBLISHERS * PUBLISHES_EACH)
        self.assertEqual({pull.pocket for pull in self.pulls}, set(POCKETS))
        leases = {pull.lease: pull.consumer for pull in self.pulls}
        self.assertGreater(len(leases), 20)
        for name in (*OWN_IDS, SHARED_ID):
            self.assertIn(name, leases.values())

    def _with_connection(self, work: Callable[[Api], None]) -> None:
        api = Api(self.service.address, keep_alive=True)
        try:
            work(api)
        finally:
            api.close()

    def _publisher(self, number: int) -> Callable[[Api], None]:
        """Publish random ranks that rise over time, so that all outcomes occur."""
        choose = random.Random(number)

        def publish(api: Api) -> None:
            for step in range(PUBLISHES_EACH):
                pocket, key = choose.choice(POCKETS), choose.choice(KEYS)
                newest = 1 + step * HIGHEST_RANK // PUBLISHES_EACH
                rank = max(1, newest - choose.randrange(4))
                payload = f"{pocket} {key} {rank} by {number} at {step}".encode()
                reply = api.put(pocket, key, rank, payload)
                if reply.status == 409:
                    self.assert_refused(reply, 409, "equal_rank")
                    outcome = "equal_rank"
                else:
                    outcome = self.json(reply)["outcome"]
                self.publishes.append(Publish(pocket, key, rank, b64(payload), outcome))
                time.sleep(0.001)

        return publish

    def _consumer(self, name: str, choose: random.Random) -> Callable[[Api], None]:
        """Pull, settle some records and release, until nothing is left.

        Once all publishes are answered, a consumer settles all it gets and releases, and
        ends when no pocket is in line. A pocket that another one holds then is not
        forgotten: its holder comes back to the line after it has released it."""

        def consume(api: Api) -> None:
            while True:
                last_round = self.published.is_set()
                pull = self._pull(api, name, choose.randint(1, 3))
                if pull is None:
                    if last_round:
                        return
                    time.sleep(0.002)
                    continue
                for key, _, _ in pull.records:
                    if last_round or choose.random() < 0.7:
                        self._settle(api, pull, key, choose)
                if last_round or choose.random() < 0.8:
                    self._release(api, pull)

        return consume

    def _pull(self, api: Api, name: str, limit: int) -> Pull | None:
        sent = time.monotonic()
        reply = api.pull(name, limit)
        answered = time.monotonic()
        if self.json(reply)["outcome"] == "no_pocket":
            return None
        batch = self.batch(reply)
        records = tuple((r["record_key"], r["rank"], r["payload"]) for r in batch["records"])
        pull = Pull(batch["lease_id"], batch["pocket_key"], name, sent, answered, records)
        self.pulls.append(pull)
        return pull

    def _settle(self, api: Api, pull: Pull, key: str, choose: random.Random) -> None:
        mark = api.ack if choose.random() < 0.7 else api.nack
        reply = mark(pull.lease, pull.consumer, pull.pocket, key)
        if reply.status == 200:
            self.expiry(reply)
            self.settles.append(Settle(pull.lease, pull.pocket, key))
        else:
            self._assert_ended_by_a_sharer(pull, reply)

    def _release(self, api: Api, pull: Pull) -> None:
        sent = time.monotonic()
        reply = api.release(pull.lease, pull.consumer)
        if reply.status == 200:
            self.assertEqual(reply.json()["lease_id"], pull.lease)
            self.releases.append(Release(pull.lease, sent))
        else:
            self._assert_ended_by_a_sharer(pull, reply)

    def _assert_ended_by_a_sharer(self, pull: Pull, reply: Reply) -> None:
        """Only a consumer with the same id can have ended the lease meanwhile."""
        self.assertEqual(pull.consumer, SHARED_ID, reply)
        self.assert_refused(reply, 409, "lease_not_active")


class Batches(ServedCase):
    """`POST /records` is one command: no other request runs between its rows."""

    def test_no_pull_sees_a_part_of_a_batch(self) -> None:
        rows, batches = 50, 30
        seen: dict[str, set[int]] = {}
        published = threading.Event()

        def consume() -> None:
            api = Api(self.service.address, keep_alive=True)
            while not published.is_set() or len(seen) < batches:
                body = self.json(api.pull("c"))
                if body["outcome"] == "batch":
                    seen.setdefault(body["pocket_key"], set()).add(len(body["records"]))
                    self.assertEqual(api.release(body["lease_id"], "c").status, 200)
                elif published.is_set():
                    break  # A released pocket goes to the back, so all were seen.
            api.close()

        with ThreadPoolExecutor(1) as pool:
            consuming = pool.submit(consume)
            try:
                for number in range(batches):
                    batch = [row(f"pocket-{number}", f"k{n}", 1) for n in range(rows)]
                    self.assertEqual(self.api.publish(*batch).status, 200)
            finally:
                published.set()
            consuming.result(60)
        self.assertEqual(seen, {f"pocket-{number}": {rows} for number in range(batches)})


if __name__ == "__main__":
    unittest.main()
