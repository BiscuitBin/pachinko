"""What a failing or a standing board looks like from outside: O3, O5 to O7, O15, O17,
O18 and O28. The board is stopped and killed through the test launcher (O45).

That a restarted board keeps the anchor of the clock (O16) shows here only as an
`expires_at` that does not fall. GS05 proves it with an injected clock.
"""

import time
import unittest
from concurrent.futures import Future, ThreadPoolExecutor
from typing import override

import wire
from api import Api, dump, row, version
from case import Checks, run_with_log
from launcher import Launched, launch
from program import poll
from wire import JSON

UNKNOWN_OUTCOME = "board failed before replying; outcome unknown"
NEVER_ISSUED = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"
# Nothing tells from outside that a request has reached the gate, so a test that needs
# one there gives it this long.
ARRIVAL_S = 0.3


class LaunchedCase(Checks):
    """Each test has a service of its own, started by the launcher."""

    flags: tuple[str, ...] = ()
    service: Launched
    api: Api

    @override
    def setUp(self) -> None:
        # Cleanup goes backwards: a service that is gone ends every call that still waits.
        self.pool = ThreadPoolExecutor(64)
        self.addCleanup(self.pool.shutdown)
        self.service = launch(*self.flags)
        self.addCleanup(self.service.discard)
        self.api = Api(self.service.address)

    @override
    def run(self, result: unittest.TestResult | None = None) -> unittest.TestResult | None:
        return run_with_log(super().run, result, lambda: self.service.program)

    def readiness(self) -> str:
        """`ready`, or the message of the `503`."""
        reply = self.api.call("GET", "/readyz")
        if reply.status == 204:
            self.assert_empty(reply, 204)
            return "ready"
        return self.assert_refused(reply, 503, "not_ready")

    def crash_and_recover(self) -> None:
        """Kill the board, and wait until a new one serves. The barrier makes sure that
        the answer `ready` is the new one's."""
        self.service.tell("hold")
        self.service.tell("crash")
        self.assertTrue(poll(lambda: self.readiness() == "restarting", 5))
        self.service.tell("go")
        self.assertTrue(poll(lambda: self.readiness() == "ready", 10))

    def put_later(self, pocket: str, key: str, rank: int) -> Future[wire.Reply]:
        """Start a publish in the background, and give it the time to arrive."""
        future = self.pool.submit(self.api.put, pocket, key, rank)
        time.sleep(ARRIVAL_S)
        return future


class Restarts(LaunchedCase):
    def test_a_restart_that_takes_long(self) -> None:
        self.service.tell("hold")
        self.service.tell("crash")
        self.assertTrue(poll(lambda: self.readiness() == "restarting", 5))
        healthy = self.api.call("GET", "/healthz")
        self.assertEqual((healthy.status, healthy.body), (200, b"ok"))
        self.assert_empty(self.api.call("GET", "/nowhere"), 404)
        self.assert_empty(self.api.call("DELETE", "/records"), 405)
        # Every queue route answers before it looks at a body or a name.
        for method, target in (
            ("PUT", "/records/p/k"),
            ("PUT", "/records/"),
            ("POST", "/records"),
            ("POST", "/consumers/c/pull"),
            ("POST", "/consumers/%GG/pull"),
            ("GET", "/consumers/c/lease"),
            ("GET", "/consumers/%GG/lease"),
            ("POST", f"/leases/{NEVER_ISSUED}/ack"),
            ("POST", f"/leases/{NEVER_ISSUED}/nack"),
            ("POST", f"/leases/{NEVER_ISSUED}/renew"),
            ("POST", f"/leases/{NEVER_ISSUED}/release"),
            ("POST", "/leases/x/release"),
        ):
            length = [] if method == "GET" else [("content-length", str(10**9))]
            for headers in ([], length):
                with (
                    self.subTest(f"{method} {target}", headers=headers),
                    wire.Connection(self.service.address) as connection,
                ):
                    connection.send(wire.head(method, target, headers))
                    message = self.assert_refused(connection.read_reply(), 503, "not_ready")
                    self.assertEqual(message, "restarting")
        self.service.tell("go")
        self.assertTrue(poll(lambda: self.readiness() == "ready", 10))
        self.assert_outcome(self.api.put("p", "k", 1), "created")

    def test_callers_across_a_crash(self) -> None:
        """One whose command was sent to the board, and some that still wait (O5, O28).

        Without `hold`: that keeps the supervisor from ending the gate as well, which is
        what answers the callers."""
        self.service.tell("suspend")
        sent = self.put_later("p", "sent", 1)
        waiting = [self.put_later("p", f"waits-{number}", 1) for number in range(3)]
        self.service.tell("crash")
        message = self.assert_refused(sent.result(10), 503, "not_ready")
        self.assertEqual(message, UNKNOWN_OUTCOME)
        for reply in waiting:
            message = self.assert_refused(reply.result(10), 503, "not_ready")
            self.assertEqual(message, "restarting")
        self.assertTrue(poll(lambda: self.readiness() == "ready", 10))
        # None of them reached the new board.
        self.assert_outcome(self.api.pull("c"), "no_pocket")

    def test_a_new_board_is_empty_and_knows_no_earlier_lease(self) -> None:
        self.api.publish(row("p", "a", 5), row("p", "b", 5))
        before = self.batch(self.api.pull("c"))
        self.crash_and_recover()
        self.assert_empty(self.api.lease("c"), 204)
        self.assert_outcome(self.api.pull("c"), "no_pocket")
        self.assert_outcome(self.api.put("p", "a", 5), "created")  # No rank remembered.
        after = self.batch(self.api.pull("c"))
        self.assertGreater(after["lease_id"], before["lease_id"])
        self.assertGreaterEqual(after["expires_at"], before["expires_at"])
        old = before["lease_id"]
        for reply in (
            self.api.ack(old, "c", "p", "a"),
            self.api.nack(old, "c", "p", "a"),
            self.api.renew(old, "c"),
            self.api.release(old, "c"),
        ):
            self.assert_refused(reply, 409, "lease_not_active")
        self.assertEqual(
            self.held(self.api.lease("c"))["records"],
            [{"record_key": "a", "rank": 5, "payload": "", "mark": "unsettled"}],
        )

    def test_lease_ids_rise_over_many_leases_and_a_crash(self) -> None:
        ids = []
        for _ in range(2):
            self.api.put("p", "k", 1)
            for _ in range(200):  # Fast enough for several in one millisecond.
                lease = self.batch(self.api.pull("c"))["lease_id"]
                ids.append(lease)
                self.assertEqual(self.api.release(lease, "c").status, 200)
            self.crash_and_recover()
        self.assertEqual(ids, sorted(set(ids)))

    def test_the_fourth_crash_in_a_minute_ends_the_service(self) -> None:
        for _ in range(3):
            self.crash_and_recover()
        self.assert_outcome(self.api.put("p", "k", 1), "created")
        body = dump(version(1))
        with (
            wire.Connection(self.service.address) as busy,
            wire.Connection(self.service.address) as older,
        ):
            # A request in flight keeps the first window of the shutdown open.
            length = ("content-length", str(len(body)))
            busy.send(wire.head("PUT", "/records/p/k", [JSON, length]) + body[:5])
            time.sleep(ARRIVAL_S)
            older.send(wire.request_bytes("GET", "/readyz"))
            self.assert_empty(older.read_reply(), 204)
            self.service.program.write("crash")

            def says_stopping() -> bool:
                older.send(wire.request_bytes("GET", "/readyz"))
                reply = older.read_reply()
                return reply.status == 503 and reply.json()["message"] == "stopping"

            self.assertTrue(poll(says_stopping, 5))
        self.assertEqual(self.service.program.wait(), 1, self.service.program.log())
        self.assertNotEqual(self.service.program.stderr.text(), "")


class StandingBoard(LaunchedCase):
    """The board takes no command, as it does behind a very long one."""

    flags = ("--request-timeout-ms", "1500")

    def test_requests_wait_and_none_is_refused_for_their_number(self) -> None:
        self.service.tell("suspend")
        futures = [self.pool.submit(self.api.put, f"p{number}", "k", 1) for number in range(50)]
        time.sleep(ARRIVAL_S)
        self.assertEqual(self.readiness(), "ready")
        self.assertEqual(self.api.call("GET", "/healthz").body, b"ok")
        self.assertFalse(any(future.done() for future in futures))
        self.service.tell("resume")
        for future in futures:
            self.assert_outcome(future.result(10), "created")

    def test_a_publish_that_timed_out_can_be_sent_again(self) -> None:
        self.service.tell("suspend")
        started = time.monotonic()
        futures = [self.put_later("p", key, 1) for key in ("sent", "waits")]
        for future in futures:
            self.assert_refused(future.result(10), 408, "request_timeout")
        self.assertGreaterEqual(time.monotonic() - started, 1.4)
        # The probes have no such limit, and the board's silence is not theirs.
        self.assertEqual(self.readiness(), "ready")
        self.service.tell("resume")
        # O18: the first had reached the board, so it applies. The second had not.
        time.sleep(ARRIVAL_S)
        self.assert_refused(self.api.put("p", "sent", 1), 409, "equal_rank")
        self.assert_outcome(self.api.put("p", "waits", 1), "new_key")

    def test_a_pull_that_timed_out_grants_no_lease(self) -> None:
        self.api.put("p", "k", 1)
        self.service.tell("suspend")
        futures = [self.pool.submit(self.api.pull, name) for name in ("one", "two")]
        for future in futures:
            self.assert_refused(future.result(10), 408, "request_timeout")
        self.service.tell("resume")
        self._assert_nobody_holds_it("one", "two")

    def test_a_pull_whose_client_left_grants_no_lease(self) -> None:
        self.api.put("p", "k", 1)
        self.service.tell("suspend")
        for name in ("one", "two"):  # One at the board, one that waits.
            with wire.Connection(self.service.address) as connection:
                pull = dump({"limit": 1})
                connection.send(wire.request_bytes("POST", f"/consumers/{name}/pull", pull))
                time.sleep(ARRIVAL_S)
        time.sleep(ARRIVAL_S)
        self.service.tell("resume")
        self._assert_nobody_holds_it("one", "two")

    def _assert_nobody_holds_it(self, *names: str) -> None:
        batch = self.batch(self.api.pull("three"))
        self.assertEqual([r["record_key"] for r in batch["records"]], ["k"])
        for name in names:
            self.assert_empty(self.api.lease(name), 204)


if __name__ == "__main__":
    unittest.main()
