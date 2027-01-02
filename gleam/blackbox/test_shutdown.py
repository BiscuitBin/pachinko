"""`docs/reference/http-api.md`: "Readiness" and "Shutdown", with O3, O4 and O41."""

import signal
import time
import unittest
from typing import override

import wire
from api import b64, dump, version
from case import FreshCase
from program import accepts, poll
from wire import JSON

BODY = dump(version(1))
GRACE_MS = 1500
SLACK_S = 3.0  # for a busy machine, on top of a promised time


class OpenRequest:
    """A request in flight: its head was sent, and half of its body."""

    def __init__(self, address: wire.Address) -> None:
        self.connection = wire.Connection(address)
        length = ("content-length", str(len(BODY)))
        self.connection.send(wire.head("PUT", "/records/p/k", [JSON, length]) + BODY[:5])
        time.sleep(0.1)  # Nothing tells from outside when the service has read the head.

    def finish(self) -> wire.Reply:
        self.connection.send(BODY[5:])
        return self.connection.read_reply()


class Shutdown(FreshCase):
    @override
    def setUp(self) -> None:
        """Each test starts the service with its own grace."""

    def start_with_grace(self, grace_ms: int) -> None:
        self.start("--shutdown-grace-ms", str(grace_ms))

    def open_request(self) -> OpenRequest:
        request = OpenRequest(self.service.address)
        self.addCleanup(request.connection.close)
        return request

    def stop_with(self, number: signal.Signals = signal.SIGTERM) -> float:
        self.service.program.send(number)
        return time.monotonic()

    def assert_exits_0(self, since: float, at_least: float, at_most: float) -> None:
        status = self.service.program.wait(at_most + SLACK_S)
        took = time.monotonic() - since
        self.assertEqual(status, 0, self.service.program.log())
        self.assertGreaterEqual(took, at_least)

    def test_either_signal_stops_an_idle_service_at_once(self) -> None:
        for number in (signal.SIGTERM, signal.SIGINT):
            with self.subTest(number):
                self.start_with_grace(60_000)
                self.api.put("p", "k", 1)
                # Both windows end early: nothing is open and nothing remains.
                self.assert_exits_0(self.stop_with(number), 0, 5)
                self.assertFalse(accepts(self.service.address))

    def test_an_idle_connection_does_not_change_the_exit_status(self) -> None:
        self.start_with_grace(GRACE_MS)
        with wire.Connection(self.service.address) as connection:
            connection.send(wire.request_bytes("GET", "/healthz"))
            self.assertEqual(connection.read_reply().status, 200)
            self.assert_exits_0(self.stop_with(), 0, 2 * GRACE_MS / 1000)

    def test_a_request_in_flight_may_finish(self) -> None:
        self.start_with_grace(20_000)
        request = self.open_request()
        since = self.stop_with()
        self.assertTrue(
            poll(lambda: not accepts(self.service.address), 5), "still accepts connections"
        )
        self.assertTrue(self.service.program.is_running())
        self.assert_outcome(request.finish(), "created")
        self.assert_exits_0(since, 0, 10)  # The window ends with the last request.

    def test_a_large_reply_on_its_way_arrives_whole(self) -> None:
        """Larger than what the two sockets hold, and read only after the signal."""
        self.start_with_grace(20_000)
        mebibyte = b"x" * 1024 * 1024
        for number in range(12):
            self.assertEqual(self.api.put("p", f"k{number}", 1, mebibyte).status, 200)
        with wire.Connection(self.service.address) as connection:
            pull = dump({"limit": 100})
            connection.send(wire.request_bytes("POST", "/consumers/c/pull", pull))
            time.sleep(0.5)
            since = self.stop_with()
            self.assertTrue(poll(lambda: not accepts(self.service.address), 5))
            records = self.batch(connection.read_reply())["records"]
        self.assertEqual([r["payload"] for r in records], [b64(mebibyte)] * 12)
        self.assert_exits_0(since, 0, 10)

    def test_readyz_says_stopping_on_a_connection_that_is_still_open(self) -> None:
        """New connections are refused, so only an older connection can ask. It is still
        served while another request is in flight (O67)."""
        self.start_with_grace(20_000)
        request = self.open_request()
        with wire.Connection(self.service.address) as older:
            older.send(wire.request_bytes("GET", "/readyz"))
            self.assert_empty(older.read_reply(), 204)
            self.stop_with()
            self.assertTrue(poll(lambda: not accepts(self.service.address), 5))
            older.send(wire.request_bytes("GET", "/readyz"))
            message = self.assert_refused(older.read_reply(), 503, "not_ready")
            self.assertEqual(message, "stopping")
        self.assert_outcome(request.finish(), "created")

    def test_a_request_that_stays_open_is_cut_without_a_reply(self) -> None:
        self.start("--shutdown-grace-ms", str(GRACE_MS), "--log-level", "warn")
        request = self.open_request()
        since = self.stop_with()
        with self.assertRaises(wire.NoReply):
            request.connection.read_reply()
        self.assert_exits_0(since, GRACE_MS / 1000 * 0.9, 2 * GRACE_MS / 1000)
        # O4 asks for a warning, and nothing below a warning is logged here.
        self.assertNotEqual(self.service.program.stderr.text(), "")

    def test_no_grace_cuts_a_request_at_once(self) -> None:
        self.start_with_grace(0)
        request = self.open_request()
        since = self.stop_with()
        with self.assertRaises(wire.NoReply):
            request.connection.read_reply()
        self.assert_exits_0(since, 0, 1)

    def test_a_second_signal_changes_nothing(self) -> None:
        self.start_with_grace(GRACE_MS)
        self.open_request()
        since = self.stop_with()
        for number in (signal.SIGTERM, signal.SIGINT):
            time.sleep(0.1)
            self.stop_with(number)
        self.assert_exits_0(since, GRACE_MS / 1000 * 0.9, 2 * GRACE_MS / 1000)

    def test_a_new_start_is_empty_and_knows_no_earlier_lease(self) -> None:
        self.start_with_grace(GRACE_MS)
        self.api.put("p", "k", 5)
        lease = self.batch(self.api.pull("c"))["lease_id"]
        self.service.stop()
        self.start_with_grace(GRACE_MS)
        self.assert_empty(self.api.lease("c"), 204)
        self.assert_outcome(self.api.pull("c"), "no_pocket")
        self.assert_refused(self.api.renew(lease, "c"), 409, "lease_not_active")
        self.assert_outcome(self.api.put("p", "k", 5), "created")


if __name__ == "__main__":
    unittest.main()
