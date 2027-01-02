"""`docs/reference/http-api.md`: "Routes", "Replies", "Error codes"."""

import time
import unittest

import wire
from api import b64, dump, encoded, row
from case import CLOCK_SLACK_MS, ServedCase

MAX_RANK = 2**63 - 1
DEFAULT_LEASE_TTL_MS = 300_000
NEVER_ISSUED = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"


class Routes(ServedCase):
    """Every route and its rules, on a service that hands out at most three records."""

    flags = ("--max-pull-batch", "3")

    # --- publish ---------------------------------------------------------------------

    def test_put_answers_each_outcome(self) -> None:
        self.assert_outcome(self.api.put(self.pocket, "k1", 5), "created")
        self.assert_outcome(self.api.put(self.pocket, "k2", 5), "new_key")
        self.assert_outcome(self.api.put(self.pocket, "k1", 6), "superseded")
        self.assert_outcome(self.api.put(self.pocket, "k1", 4), "stale")

    def test_put_refuses_an_equal_rank_whatever_the_payload(self) -> None:
        self.api.put(self.pocket, "k", 5, b"first")
        for payload in (b"first", b"other"):
            reply = self.api.put(self.pocket, "k", 5, payload)
            message = self.assert_refused(reply, 409, "equal_rank")
            self.assertIn(self.pocket, message)
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual(
            batch["records"], [{"record_key": "k", "rank": 5, "payload": b64(b"first")}]
        )

    def test_post_answers_in_row_order_and_equal_rank_undoes_nothing(self) -> None:
        other = self.pocket + "/other"
        reply = self.api.publish(
            row(self.pocket, "a", 2, b"a2"),
            row(self.pocket, "a", 2, b"again"),
            row(self.pocket, "b", 1, b"b1"),
            row(self.pocket, "a", 1, b"a1"),
            row(self.pocket, "a", 3, b"a3"),
            row(other, "a", 2, b"other"),
        )
        self.assert_json(
            reply,
            {"outcomes": ["created", "equal_rank", "new_key", "stale", "superseded", "created"]},
        )
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual(batch["pocket_key"], self.pocket)
        self.assertEqual(
            batch["records"],
            [
                {"record_key": "a", "rank": 3, "payload": b64(b"a3")},
                {"record_key": "b", "rank": 1, "payload": b64(b"b1")},
            ],
        )

    def test_a_key_that_left_is_judged_by_its_remembered_rank(self) -> None:
        self.api.put(self.pocket, "k", 5)
        self._settle_and_release("ack")
        self.assert_outcome(self.api.put(self.pocket, "k", 4), "stale")
        self.assert_refused(self.api.put(self.pocket, "k", 5), 409, "equal_rank")
        self.assert_json(
            self.api.publish(row(self.pocket, "k", 4), row(self.pocket, "k", 5)),
            {"outcomes": ["stale", "equal_rank"]},
        )
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")  # Nothing revived it.
        self.assert_outcome(self.api.put(self.pocket, "k", 6), "new_key")
        self._settle_and_release("nack")
        self.assert_outcome(self.api.put(self.pocket, "k", 5), "stale")
        self.assert_refused(self.api.put(self.pocket, "k", 6), 409, "equal_rank")
        self.assert_outcome(self.api.put(self.pocket, "k", 7), "new_key")

    def test_a_key_that_left_at_the_highest_rank_accepts_nothing_newer(self) -> None:
        self.api.put(self.pocket, "k", MAX_RANK)
        self._settle_and_release("ack")
        self.assert_refused(self.api.put(self.pocket, "k", MAX_RANK), 409, "equal_rank")
        self.assert_outcome(self.api.put(self.pocket, "k", MAX_RANK - 1), "stale")

    def test_a_publish_over_a_held_record_answers_superseded(self) -> None:
        self.api.put(self.pocket, "k", 1)
        self.batch(self.api.pull(self.consumer))
        self.assert_outcome(self.api.put(self.pocket, "k", 2), "superseded")
        self.assert_refused(self.api.put(self.pocket, "k", 2), 409, "equal_rank")
        self.assert_outcome(self.api.put(self.pocket, "k", 1), "stale")  # Below the newest.

    def test_ranks_of_two_pockets_are_not_compared(self) -> None:
        self.api.put(self.pocket, "k", 9)
        self.assert_outcome(self.api.put(self.pocket + "/other", "k", 1), "created")
        self.assert_outcome(self.api.put(self.pocket, "other", 1), "new_key")

    def _settle_and_release(self, mark: str) -> None:
        batch = self.batch(self.api.pull(self.consumer))
        settle = self.api.ack if mark == "ack" else self.api.nack
        for record in batch["records"]:
            self.expiry(settle(batch["lease_id"], self.consumer, self.pocket, record["record_key"]))
        self.assert_json(
            self.api.release(batch["lease_id"], self.consumer),
            {"pocket": "idle", "lease_id": batch["lease_id"]},
        )

    # --- pull and lease --------------------------------------------------------------

    def test_pull_answers_a_batch_and_get_lease_shows_it(self) -> None:
        trace = {"traceparent": "any text"}
        self.api.put(self.pocket, "k1", 1, b"hello", trace)
        self.api.put(self.pocket, "k2", -7)
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual(
            batch,
            {
                "outcome": "batch",
                "lease_id": batch["lease_id"],
                "pocket_key": self.pocket,
                "expires_at": batch["expires_at"],
                "records": [
                    {"record_key": "k1", "rank": 1, "payload": "aGVsbG8=", "trace_context": trace},
                    {"record_key": "k2", "rank": -7, "payload": ""},
                ],
            },
        )
        self.api.ack(batch["lease_id"], self.consumer, self.pocket, "k1")
        expires_at = self.expiry(self.api.nack(batch["lease_id"], self.consumer, self.pocket, "k2"))
        self.assert_json(
            self.api.lease(self.consumer),
            {
                "lease_id": batch["lease_id"],
                "pocket_key": self.pocket,
                "expires_at": expires_at,
                "records": [
                    {
                        "record_key": "k1",
                        "rank": 1,
                        "payload": "aGVsbG8=",
                        "trace_context": trace,
                        "mark": "acked",
                    },
                    {"record_key": "k2", "rank": -7, "payload": "", "mark": "nacked"},
                ],
            },
        )

    def test_pull_is_capped_and_get_lease_is_not(self) -> None:
        self.api.publish(*(row(self.pocket, f"k{number}", number) for number in range(8)))
        first = self.batch(self.api.pull(self.consumer, 1000))
        self.assertEqual([r["record_key"] for r in first["records"]], ["k0", "k1", "k2"])
        second = self.batch(self.api.pull(self.consumer, MAX_RANK))
        self.assertEqual(second["lease_id"], first["lease_id"])
        self.assertEqual([r["record_key"] for r in second["records"]], ["k3", "k4", "k5"])
        third = self.batch(self.api.pull(self.consumer))
        self.assertEqual([r["record_key"] for r in third["records"]], ["k6", "k7"])
        self.assertEqual(self.batch(self.api.pull(self.consumer))["records"], [])
        lease = self.held(self.api.lease(self.consumer))
        self.assertEqual(
            [(r["record_key"], r["mark"]) for r in lease["records"]],
            [(f"k{number}", "unsettled") for number in range(8)],
        )

    def test_pull_hands_out_no_more_than_the_limit(self) -> None:
        self.api.publish(*(row(self.pocket, f"k{number}", 1) for number in range(3)))
        batch = self.batch(self.api.pull(self.consumer, 2))
        self.assertEqual([r["record_key"] for r in batch["records"]], ["k0", "k1"])

    def test_pull_without_a_queued_pocket(self) -> None:
        self.assert_outcome(self.api.pull(self.consumer, 1), "no_pocket")
        self.assert_empty(self.api.lease(self.consumer), 204)

    def test_a_limit_below_one_claims_nothing(self) -> None:
        for limit in (0, -1, -(2**63)):
            self.assert_outcome(self.api.pull(self.consumer, limit), "nothing_claimed")
        self.api.put(self.pocket, "k", 1)
        self.assert_outcome(self.api.pull(self.consumer, 0), "nothing_claimed")
        self.assert_empty(self.api.lease(self.consumer), 204)
        self.assertEqual(self.batch(self.api.pull("other"))["pocket_key"], self.pocket)

    def test_a_limit_below_one_in_a_lease_extends_it(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        first = self.batch(self.api.pull(self.consumer, 1))
        time.sleep(0.01)
        second = self.batch(self.api.pull(self.consumer, 0))
        self.assertEqual(second["records"], [])
        self.assertEqual(second["lease_id"], first["lease_id"])
        self.assertGreater(second["expires_at"], first["expires_at"])

    def test_get_lease_of_an_unknown_consumer(self) -> None:
        self.assert_empty(self.api.lease("never seen before"), 204)

    def test_get_lease_does_not_extend_the_lease(self) -> None:
        self.api.put(self.pocket, "k", 1)
        batch = self.batch(self.api.pull(self.consumer))
        time.sleep(0.01)
        self.assertEqual(
            self.held(self.api.lease(self.consumer))["expires_at"], batch["expires_at"]
        )

    def test_consumers_that_share_an_id_share_its_lease(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        self.api.put(self.pocket + "/other", "k", 1)
        first = self.batch(self.api.pull(self.consumer, 1))
        second = self.batch(self.api.pull(self.consumer, 1))
        self.assertEqual(second["lease_id"], first["lease_id"])
        self.assertEqual([r["record_key"] for r in second["records"]], ["b"])

    # --- ack, nack, renew, release ---------------------------------------------------

    def test_ack_nack_and_renew_answer_when_the_lease_ends(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        before = time.time() * 1000
        batch = self.batch(self.api.pull(self.consumer))
        lease = batch["lease_id"]
        seen = [
            batch["expires_at"],
            self.expiry(self.api.ack(lease, self.consumer, self.pocket, "a")),
            self.expiry(self.api.nack(lease, self.consumer, self.pocket, "b")),
            self.expiry(self.api.renew(lease, self.consumer)),
        ]
        after = time.time() * 1000
        self.assertEqual(seen, sorted(seen))
        self.assertGreaterEqual(seen[0], before + DEFAULT_LEASE_TTL_MS - CLOCK_SLACK_MS)
        self.assertLessEqual(seen[-1], after + DEFAULT_LEASE_TTL_MS + CLOCK_SLACK_MS)

    def test_repeating_a_mark_succeeds_and_changing_it_does_not(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        lease = self.batch(self.api.pull(self.consumer))["lease_id"]
        for first, other, key in (
            (self.api.ack, self.api.nack, "a"),
            (self.api.nack, self.api.ack, "b"),
        ):
            self.expiry(first(lease, self.consumer, self.pocket, key))
            expires_at = self.expiry(first(lease, self.consumer, self.pocket, key))
            time.sleep(0.01)
            refused = other(lease, self.consumer, self.pocket, key)
            self.assert_refused(refused, 409, "mark_conflict")
            held = self.held(self.api.lease(self.consumer))
            self.assertEqual(held["expires_at"], expires_at)  # A refusal extends nothing.
        self.assertEqual([r["mark"] for r in held["records"]], ["acked", "nacked"])

    def test_release_answers_queued_or_idle_and_the_ended_lease(self) -> None:
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1))
        for key, fate in (("a", "queued"), ("b", "idle")):
            lease = self.batch(self.api.pull(self.consumer, 1))["lease_id"]
            self.expiry(self.api.ack(lease, self.consumer, self.pocket, key))
            self.assert_json(
                self.api.release(lease, self.consumer), {"pocket": fate, "lease_id": lease}
            )
            self.assert_empty(self.api.lease(self.consumer), 204)
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_a_record_that_the_lease_does_not_hold(self) -> None:
        other = self.pocket + "/other"
        self.api.publish(row(self.pocket, "a", 1), row(self.pocket, "b", 1), row(other, "a", 1))
        batch = self.batch(self.api.pull(self.consumer, 1))
        for mark in (self.api.ack, self.api.nack):
            for pocket, key in ((self.pocket, "b"), (self.pocket, "no such key"), (other, "a")):
                with self.subTest(pocket=pocket, key=key):
                    reply = mark(batch["lease_id"], self.consumer, pocket, key)
                    self.assert_refused(reply, 404, "record_not_held")
        self.assertEqual(
            self.held(self.api.lease(self.consumer))["expires_at"], batch["expires_at"]
        )

    def _actions(self, lease: str, consumer: str) -> dict[str, wire.Reply]:
        return {
            "ack": self.api.ack(lease, consumer, self.pocket, "k"),
            "nack": self.api.nack(lease, consumer, self.pocket, "k"),
            "renew": self.api.renew(lease, consumer),
            "release": self.api.release(lease, consumer),
        }

    def test_the_lease_of_another_consumer(self) -> None:
        self.api.put(self.pocket, "k", 1)
        batch = self.batch(self.api.pull(self.consumer))
        for action, reply in self._actions(batch["lease_id"], "somebody else").items():
            with self.subTest(action):
                self.assert_refused(reply, 403, "lease_not_yours")
        held = self.held(self.api.lease(self.consumer))
        self.assertEqual(held["expires_at"], batch["expires_at"])
        self.assertEqual(held["records"][0]["mark"], "unsettled")

    def test_a_lease_that_ended_or_never_was(self) -> None:
        self.api.put(self.pocket, "k", 1)
        ended = self.batch(self.api.pull(self.consumer))["lease_id"]
        self.assertEqual(self.api.release(ended, self.consumer).status, 200)
        # The same consumer holds the same pocket and key again, under a new lease.
        successor = self.batch(self.api.pull(self.consumer))
        self.assertGreater(successor["lease_id"], ended)
        for lease in (ended, NEVER_ISSUED):
            for action, reply in self._actions(lease, self.consumer).items():
                with self.subTest(action, lease=lease):
                    self.assert_refused(reply, 409, "lease_not_active")
        held = self.held(self.api.lease(self.consumer))
        self.assertEqual(held["lease_id"], successor["lease_id"])
        self.assertEqual(held["records"][0]["mark"], "unsettled")

    # --- probes, unknown paths and wrong methods -------------------------------------

    def test_healthz_and_readyz(self) -> None:
        reply = self.api.call("GET", "/healthz")
        self.assertEqual((reply.status, reply.body), (200, b"ok"))
        self.assertEqual(reply.all("content-type"), ["text/plain; charset=utf-8"])  # O21
        self.assert_empty(self.api.call("GET", "/readyz"), 204)

    def test_unknown_paths(self) -> None:
        for method, target in (
            ("GET", "/"),
            ("GET", "/record"),
            ("GET", "/healthz/"),
            ("GET", "/readyz/x"),
            ("GET", "/HEALTHZ"),
            ("GET", "//healthz"),
            ("GET", "/./healthz"),
            ("GET", "/x/../healthz"),
            ("GET", "/%68ealthz"),  # O60: a fixed part is matched as it is written
            ("POST", "/consumers"),
            ("POST", "/consumers/c"),
            ("POST", "/consumers/c/x"),
            ("POST", "/consumers/a/b/pull"),
            ("POST", "/consumers/c/pull/"),
            ("POST", "/leases"),
            ("POST", f"/leases/{NEVER_ISSUED}"),
            ("POST", f"/leases/{NEVER_ISSUED}/steal"),
            ("POST", f"/leases/{NEVER_ISSUED}/ack/"),
        ):
            with self.subTest(f"{method} {target}"):
                body = {"limit": 1} if method == "POST" else None
                self.assert_empty(self.api.call(method, target, body), 404)

    def test_wrong_methods(self) -> None:
        paths = {
            "/healthz": "GET",
            "/readyz": "GET",
            "/records": "POST",
            "/records/a/k": "PUT",
            "/records/": "PUT",
            f"/consumers/{encoded(self.consumer)}/pull": "POST",
            f"/consumers/{encoded(self.consumer)}/lease": "GET",
            f"/leases/{NEVER_ISSUED}/ack": "POST",
            f"/leases/{NEVER_ISSUED}/nack": "POST",
            f"/leases/{NEVER_ISSUED}/renew": "POST",
            f"/leases/{NEVER_ISSUED}/release": "POST",
        }
        for target, allowed in paths.items():
            for method in ("GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"):
                if method == allowed:
                    continue
                with self.subTest(f"{method} {target}"):
                    reply = self.api.call(method, target)
                    self.assert_empty(reply, 405)
                    self.assertEqual(reply.all("allow"), [allowed])  # O36

    def test_several_requests_on_one_connection(self) -> None:
        with wire.Connection(self.service.address) as connection:
            for method, target, status in (
                ("GET", "/healthz", 200),
                ("HEAD", "/healthz", 405),
                ("GET", "/readyz", 204),
                ("GET", "/nowhere", 404),
                ("GET", "/healthz", 200),
            ):
                connection.send(wire.request_bytes(method, target))
                self.assertEqual(connection.read_reply(method).status, status, target)

    def test_a_release_does_not_overtake_the_ack_before_it(self) -> None:
        """Both are sent at once. The blanks make the ack the slower one to read."""
        names = {"pocket_key": self.pocket, "record_key": "k"}
        ack = dump({"consumer_id": self.consumer} | names) + b" " * 200_000
        release = dump({"consumer_id": self.consumer})
        with wire.Connection(self.service.address) as connection:
            for rank in range(1, 51):
                self.api.put(self.pocket, "k", rank)
                lease = self.batch(self.api.pull(self.consumer))["lease_id"]
                connection.send(
                    wire.request_bytes("POST", f"/leases/{lease}/ack", ack)
                    + wire.request_bytes("POST", f"/leases/{lease}/release", release)
                )
                self.expiry(connection.read_reply())
                self.assert_json(
                    connection.read_reply(), {"pocket": "idle", "lease_id": lease}
                )


class BrokenHttp(ServedCase):
    """Requests that are no HTTP/1.1, which the server library may answer itself (O51)."""

    def test_no_broken_request_answers_500(self) -> None:
        length = "content-length"
        for name, data in {
            "a negative length": wire.head("POST", "/records", [wire.JSON, (length, "-5")]),
            "a length in words": wire.head("POST", "/records", [wire.JSON, (length, "five")]),
            "two lengths": wire.head("POST", "/records", [(length, "5"), (length, "6")]) + b"x" * 6,
            "no host": b"GET /healthz HTTP/1.1\r\n\r\n",
            "another version": b"GET /healthz HTTP/3.0\r\nhost: x\r\n\r\n",
            "HTTP/2": b"PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n",
            "no request line": b"hello\r\n\r\n",
            "a header without a colon": b"GET /healthz HTTP/1.1\r\nhost: x\r\nbroken\r\n\r\n",
            "an unknown coding": wire.head(
                "POST", "/records", [wire.JSON, ("transfer-encoding", "rot13")]
            ),
            "a broken chunk": wire.head(
                "POST", "/records", [wire.JSON, ("transfer-encoding", "chunked")]
            )
            + b"zz\r\n\r\n",
        }.items():
            with self.subTest(name), wire.Connection(self.service.address) as connection:
                connection.send(data)
                try:
                    reply = connection.read_reply()
                except wire.NoReply:
                    continue  # O68: closing without a reply is right too.
                self.assertIn(reply.status, (400, 501, 505), reply)
                self.assertEqual(reply.all("server"), [])
        self.assert_empty(self.api.call("GET", "/readyz"), 204)

    def test_a_very_long_path_does_no_harm(self) -> None:
        reply = self.api.call("GET", "/" + "x" * 100_000)
        self.assertIn(reply.status, (404, 414, 431), reply)
        self.assert_empty(self.api.call("GET", "/readyz"), 204)

    def test_a_long_consumer_id_is_served_or_answers_414(self) -> None:
        """A request line has a limit of its own, which the page does not name."""
        self.assert_outcome(self.api.pull("x" * 7_000), "no_pocket")
        target = "/consumers/" + "x" * 9_000
        with wire.Connection(self.service.address) as connection:
            connection.send(f"POST {target}".encode())  # The line does not end here.
            self.assert_empty(connection.read_reply(), 414)
        reply = self.api.pull("x" * 9_000)
        if reply.status == 200:  # The whole line arrived at once.
            self.assert_outcome(reply, "no_pocket")
        else:
            self.assert_empty(reply, 414)
        self.assert_empty(self.api.call("GET", "/readyz"), 204)


if __name__ == "__main__":
    unittest.main()
