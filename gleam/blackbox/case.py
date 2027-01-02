"""What the test groups share: a started program for each group, and the checks that
every reply must pass."""

import re
import sys
import unittest
from typing import Any, ClassVar, override

from api import Api, Json
from program import Program, Service, serve
from wire import Reply

LEASE_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
# The service and the tests read the same wall clock, but the service reads it once at
# start and adds elapsed time (O8), so the two may drift apart a little.
CLOCK_SLACK_MS = 250


class Checks(unittest.TestCase):
    """Checks of one reply against `docs/reference/http-api.md`."""

    maxDiff = None

    @property
    def pocket(self) -> str:
        """A pocket key of this test alone."""
        return f"pocket/{self._testMethodName}"

    @property
    def consumer(self) -> str:
        """A consumer id of this test alone."""
        return f"consumer-{self._testMethodName}"

    def assert_json(self, reply: Reply, expected: Any, status: int = 200) -> None:
        """Exactly this JSON value. The order of its fields is free."""
        self.assertEqual(self.json(reply, status), expected)

    def json(self, reply: Reply, status: int = 200) -> Any:
        self.assertEqual(reply.status, status, reply)
        self.assertEqual(reply.all("content-type"), ["application/json"], reply)  # O21
        self._assert_no_server_header(reply)
        return reply.json()

    def assert_refused(self, reply: Reply, status: int, code: str) -> str:
        """An error body with this code. Returns the message."""
        body = self.json(reply, status)
        self.assertEqual(set(body), {"error", "message"}, body)
        self.assertEqual(body["error"], code, body)
        self.assertIsInstance(body["message"], str)
        self.assertNotEqual(body["message"], "")
        return body["message"]

    def assert_bad_request(self, reply: Reply) -> str:
        return self.assert_refused(reply, 400, "bad_request")

    def assert_empty(self, reply: Reply, status: int) -> None:
        """A reply with no body, and so with no content type (O21)."""
        self.assertEqual(reply.status, status, reply)
        self.assertEqual(reply.body, b"", reply)
        self.assertEqual(reply.all("content-type"), [], reply)
        self._assert_no_server_header(reply)

    def assert_outcome(self, reply: Reply, outcome: str) -> None:
        """The answer of a publish, or of a pull that got nothing."""
        self.assert_json(reply, {"outcome": outcome})

    def batch(self, reply: Reply) -> Json:
        """A batch, with the right fields and forms."""
        body = self.json(reply)
        self.assertEqual(
            set(body), {"outcome", "lease_id", "pocket_key", "expires_at", "records"}, body
        )
        self.assertEqual(body["outcome"], "batch")
        self._assert_lease_fields(body)
        return body

    def held(self, reply: Reply) -> Json:
        """What `GET .../lease` shows, with the right fields and forms."""
        body = self.json(reply)
        self.assertEqual(set(body), {"lease_id", "pocket_key", "expires_at", "records"}, body)
        self._assert_lease_fields(body)
        return body

    def expiry(self, reply: Reply) -> int:
        """The `expires_at` that ack, nack and renew answer, alone."""
        body = self.json(reply)
        self.assertEqual(set(body), {"expires_at"}, body)
        self.assertIs(type(body["expires_at"]), int)
        return body["expires_at"]

    def _assert_lease_fields(self, body: Json) -> None:
        self.assertRegex(body["lease_id"], LEASE_ID)
        self.assertIs(type(body["expires_at"]), int)
        self.assertIsInstance(body["records"], list)

    def _assert_no_server_header(self, reply: Reply) -> None:
        self.assertEqual(reply.all("server"), [], reply)  # O48


class ServedCase(Checks):
    """A group with one program for all its tests. Each test starts with no pocket in
    line, and uses consumer ids of its own."""

    flags: ClassVar[tuple[str, ...]] = ()
    service: ClassVar[Service]
    api: Api

    @classmethod
    @override
    def setUpClass(cls) -> None:
        cls.service = serve(*cls.flags)
        cls.addClassCleanup(cls.service.stop)

    @override
    def setUp(self) -> None:
        self.api = Api(self.service.address)
        self._empty_the_line()

    @override
    def run(self, result: unittest.TestResult | None = None) -> unittest.TestResult | None:
        return run_with_log(super().run, result, lambda: self.service.program)

    def _empty_the_line(self) -> None:
        """Take every queued pocket that an earlier test left, and ack its records."""
        while (body := self.json(self.api.pull("janitor")))["outcome"] == "batch":
            while body["records"]:
                for record in body["records"]:
                    self.expiry(
                        self.api.ack(
                            body["lease_id"], "janitor", body["pocket_key"], record["record_key"]
                        )
                    )
                body = self.batch(self.api.pull("janitor"))
            self.assertEqual(self.api.release(body["lease_id"], "janitor").status, 200)


class FreshCase(Checks):
    """A group in which each test starts a program of its own, for tests that wait for
    lapses, need an empty board, or end the program."""

    flags: ClassVar[tuple[str, ...]] = ()
    service: Service
    api: Api

    @override
    def setUp(self) -> None:
        self.start(*self.flags)

    def start(self, *flags: str) -> None:
        self.service = serve(*flags)
        self.addCleanup(self.service.discard)
        self.api = Api(self.service.address)

    @override
    def run(self, result: unittest.TestResult | None = None) -> unittest.TestResult | None:
        return run_with_log(super().run, result, lambda: self.service.program)


def run_with_log(run: Any, result: unittest.TestResult | None, program: Any) -> Any:
    """Run one test, and print the program's log if the test fails."""
    if result is None:
        return run(result)
    before = len(result.failures) + len(result.errors)
    answer = run(result)
    if len(result.failures) + len(result.errors) > before:
        try:
            found: Program = program()
        except AttributeError:  # It never started.
            return answer
        print(found.log(), file=sys.stderr)
    return answer
