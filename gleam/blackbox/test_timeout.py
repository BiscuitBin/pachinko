"""`docs/reference/http-api.md`: "Timeout and lost pull replies", as far as it shows
without a test launcher. What needs a board that stands still is in `test_restart.py`."""

import contextlib
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor

import wire
from api import dump, row, version
from case import FreshCase, ServedCase
from program import poll
from wire import JSON

REQUEST_TIMEOUT_MS = 400


class SlowBodies(ServedCase):
    """O38: the time for a request runs from its head on, its body included."""

    flags = ("--request-timeout-ms", str(REQUEST_TIMEOUT_MS))

    def test_a_body_that_stops_coming(self) -> None:
        body = dump(version(1))
        for name, headers, part in (
            ("with a length", [JSON, ("content-length", str(len(body)))], body[:5]),
            ("with no byte of it", [JSON, ("content-length", str(len(body)))], b""),
            ("chunked", [JSON, ("transfer-encoding", "chunked")], b"5\r\n" + body[:5] + b"\r\n"),
        ):
            with self.subTest(name), wire.Connection(self.service.address) as connection:
                started = time.monotonic()
                connection.send(wire.head("PUT", f"/records/{self.pocket}/k", headers) + part)
                reply = connection.read_reply()
                waited_ms = (time.monotonic() - started) * 1000
                self.assert_refused(reply, 408, "request_timeout")
                self.assertGreaterEqual(waited_ms, REQUEST_TIMEOUT_MS * 0.9)
                self.assertLess(waited_ms, REQUEST_TIMEOUT_MS + 2000)
                self.assertTrue(connection.is_closed_by_peer(within=5))
        # Nothing of it was applied.
        self.assert_outcome(self.api.put(self.pocket, "k", 1), "created")

    def test_a_body_that_trickles_in(self) -> None:
        """One limit for the whole body: pieces that each come in time do not help. They
        keep coming here, so a limit for each piece would never end it."""
        body = dump(version(1)).ljust(200)
        answered = threading.Event()
        with wire.Connection(self.service.address) as connection:
            length = ("content-length", str(len(body)))
            connection.send(wire.head("PUT", "/records/p/k", [JSON, length]))

            def trickle() -> None:
                for byte in body:
                    if answered.wait(0.05):
                        return
                    connection.send(bytes([byte]))

            started = time.monotonic()
            with ThreadPoolExecutor(1) as pool:
                pool.submit(trickle)
                try:
                    reply = connection.read_reply()
                finally:
                    answered.set()
            waited_ms = (time.monotonic() - started) * 1000
        self.assert_refused(reply, 408, "request_timeout")
        self.assertLess(waited_ms, REQUEST_TIMEOUT_MS + 2000)

    def test_an_open_connection_without_a_request_gets_no_timeout_reply(self) -> None:
        """The limit is for a request. An idle connection may be closed, but gets no
        `408` with an error body (O66)."""
        with wire.Connection(self.service.address) as connection:
            connection.send(wire.request_bytes("GET", "/healthz"))
            self.assertEqual(connection.read_reply().status, 200)
            time.sleep(3 * REQUEST_TIMEOUT_MS / 1000)
            connection.send(wire.request_bytes("GET", "/healthz"))
            with contextlib.suppress(wire.NoReply):
                self.assertEqual(connection.read_reply().status, 200)


class LostReplies(FreshCase):
    """A pull that was applied, and whose reply nobody read."""

    def test_the_records_stay_held_and_get_lease_finds_them(self) -> None:
        self.api.publish(row("p", "a", 1), row("p", "b", 1))
        with wire.Connection(self.service.address) as connection:
            connection.send(wire.request_bytes("POST", "/consumers/c/pull", dump({"limit": 1})))
            # Another connection sees that the pull was applied. Then this one goes, with
            # its reply unread.
            self.assertTrue(poll(lambda: self.api.lease("c").status == 200, 10))
        lease = self.held(self.api.lease("c"))
        self.assertEqual([r["record_key"] for r in lease["records"]], ["a"])
        again = self.batch(self.api.pull("c"))
        self.assertEqual(again["lease_id"], lease["lease_id"])
        self.assertEqual([r["record_key"] for r in again["records"]], ["b"])
        for key in ("a", "b"):
            self.expiry(self.api.ack(lease["lease_id"], "c", "p", key))
        self.assert_json(
            self.api.release(lease["lease_id"], "c"),
            {"pocket": "idle", "lease_id": lease["lease_id"]},
        )

    def test_a_client_that_leaves_at_once_costs_nothing_lasting(self) -> None:
        """Skipped or applied, both are right. Either way the records can be had."""
        self.api.put("p", "k", 1)
        for _ in range(20):
            with wire.Connection(self.service.address) as connection:
                connection.send(wire.request_bytes("POST", "/consumers/c/pull", dump({"limit": 1})))
        time.sleep(0.2)  # Long enough for the last of them to be over.
        reply = self.api.lease("c")
        if reply.status == 200:
            lease = self.held(reply)
            self.assertEqual([r["record_key"] for r in lease["records"]], ["k"])
            self.assertEqual(self.batch(self.api.pull("c"))["records"], [])
        else:
            self.assert_empty(reply, 204)
            self.assertEqual(len(self.batch(self.api.pull("c"))["records"]), 1)


if __name__ == "__main__":
    unittest.main()
