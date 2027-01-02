"""`docs/reference/http-api.md`: "Timeout and lost pull replies", as far as it shows
without a test launcher. What needs a board that stands still is in `test_restart.py`."""

import contextlib
import time
import unittest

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
        """Each piece comes in time, the whole does not."""
        body = dump(version(1))
        with wire.Connection(self.service.address) as connection:
            connection.send(
                wire.head("PUT", "/records/p/k", [JSON, ("content-length", str(len(body)))])
            )
            started = time.monotonic()
            for byte in body[:-1]:
                connection.send(bytes([byte]))
                time.sleep(0.05)
                if time.monotonic() - started > 3 * REQUEST_TIMEOUT_MS / 1000:
                    break
            self.assert_refused(connection.read_reply(), 408, "request_timeout")

    def test_an_open_connection_without_a_request_gets_no_timeout_reply(self) -> None:
        """The limit is for a request. GUESS-7: an idle connection may be closed, but
        gets no `408` with an error body."""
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
