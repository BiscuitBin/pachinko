"""`docs/reference/http-api.md`: "Order of checks", and the limits that the checks use.

A request that fails two checks answers the first. Checks 2, 4, 5 and 7 all answer `400`
`bad_request`, so each pair of them is told apart in a batch, where the message names the
row: `records[1]`, counted from 0, at check 2, and `row 2`, counted from 1, at the others.
Pairs of them in one single `PUT`, pull or lease action cannot be told apart from
outside, except by the status of check 1, 6 or 8.
"""

import unittest
from typing import Any

import wire
from api import Json, b64, dump, row, version
from case import ServedCase
from wire import JSON, Reply

NEVER_ISSUED = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"
MAX_BODY = 2000
MAX_PAYLOAD = 16
MAX_ROWS = 3

GOOD = row("p", "k", 1)
# One row for each check that it fails.
SHAPE = GOOD | {"more": 1}  # check 2
NAME = GOOD | {"record_key": "a/b"}  # check 4
BASE64 = GOOD | {"payload": "a"}  # check 5
PAYLOAD = GOOD | {"payload": b64(b"x" * (MAX_PAYLOAD + 1))}  # check 6
TRACE = GOOD | {"trace_context": {"traceparent": ""}}  # check 7

TOO_LONG = [("content-length", str(MAX_BODY + 1))]


class Order(ServedCase):
    flags = (
        "--max-body-bytes",
        str(MAX_BODY),
        "--max-payload-bytes",
        str(MAX_PAYLOAD),
        "--max-batch-rows",
        str(MAX_ROWS),
    )

    def post(self, *rows: Any) -> Reply:
        return self.api.call("POST", "/records", {"records": list(rows)})

    def put(self, target: str, body: Json, headers: list[wire.Header] | None = None) -> Reply:
        return wire.request(self.service.address, "PUT", target, dump(body), headers)

    def head_only(self, method: str, target: str, headers: list[wire.Header]) -> Reply:
        """Send a head and no body, and read the reply all the same."""
        with wire.Connection(self.service.address) as connection:
            connection.send(wire.head(method, target, headers))
            return connection.read_reply(method)

    # --- check 1 ---------------------------------------------------------------------

    def test_check_1_comes_before_all_others_and_before_the_body(self) -> None:
        for method, target in (
            ("PUT", "/records/p/k"),
            ("PUT", "/records/"),  # before check 4
            ("PUT", "/records/a/x%2Fy"),
            ("POST", "/records"),
            ("POST", "/consumers/c/pull"),
            ("POST", "/consumers/%GG/pull"),
            ("POST", f"/leases/{NEVER_ISSUED}/ack"),
            ("POST", f"/leases/{NEVER_ISSUED}/nack"),
            ("POST", f"/leases/{NEVER_ISSUED}/renew"),
            ("POST", f"/leases/{NEVER_ISSUED}/release"),
            ("POST", "/leases/x/release"),
        ):
            for headers in ([JSON, *TOO_LONG], TOO_LONG):  # also before check 2
                with self.subTest(f"{method} {target}", headers=headers):
                    reply = self.head_only(method, target, headers)
                    self.assert_refused(reply, 413, "body_too_large")

    def test_a_body_of_just_the_limit(self) -> None:
        body = dump(version(1))
        padded = body + b" " * (MAX_BODY - len(body))
        reply = wire.request(self.service.address, "PUT", f"/records/{self.pocket}/k", padded)
        self.assert_outcome(reply, "created")
        reply = wire.request(
            self.service.address, "PUT", f"/records/{self.pocket}/k", padded + b" "
        )
        self.assert_refused(reply, 413, "body_too_large")

    def test_a_body_without_a_length_is_counted_as_it_is_read(self) -> None:
        body = dump(version(1))
        for name, size, chunk in (("small", 10, MAX_BODY), ("just", 100, MAX_BODY)):
            with self.subTest(name):
                padded = body + b" " * (chunk - len(body))
                reply = self._chunked(f"/records/{self.pocket}/{name}", padded, size)
                self.assertEqual(reply.status, 200, reply)
        padded = body + b" " * (MAX_BODY + 1 - len(body))
        reply = self._chunked(f"/records/{self.pocket}/big", padded, 100)
        self.assert_refused(reply, 413, "body_too_large")
        # Before the content type is looked at.
        reply = self._chunked(f"/records/{self.pocket}/big", padded, 100, [])
        self.assert_refused(reply, 413, "body_too_large")
        # Whatever the first chunk announces, and before it has come.
        with wire.Connection(self.service.address) as connection:
            connection.send(
                wire.head("PUT", "/records/p/k", [JSON, ("transfer-encoding", "chunked")])
                + b"40000000\r\n"
                + b" " * (MAX_BODY + 1)
            )
            self.assert_refused(connection.read_reply(), 413, "body_too_large")

    def _chunked(
        self, target: str, body: bytes, size: int, headers: list[wire.Header] | None = None
    ) -> Reply:
        kept = [JSON] if headers is None else headers
        data = wire.head("PUT", target, [*kept, ("transfer-encoding", "chunked")])
        for start in range(0, len(body), size):
            chunk = body[start : start + size]
            data += f"{len(chunk):x}\r\n".encode() + chunk + b"\r\n"
        with wire.Connection(self.service.address) as connection:
            connection.send(data + b"0\r\n\r\n")
            return connection.read_reply()

    def test_a_refused_body_is_not_taken_for_the_next_request(self) -> None:
        inner = wire.request_bytes("PUT", f"/records/{self.pocket}/k", dump(version(1)))
        outer = inner + b" " * (MAX_BODY + 1 - len(inner))
        with wire.Connection(self.service.address, timeout=2) as connection:
            connection.send(wire.request_bytes("POST", "/records", outer))
            self.assert_refused(connection.read_reply(), 413, "body_too_large")
            with self.assertRaises((wire.NoReply, TimeoutError)):
                connection.read_reply()
        self.assert_outcome(self.api.put(self.pocket, "k", 1), "created")

    def test_an_unknown_path_or_method_comes_before_check_1(self) -> None:
        self.assert_empty(self.head_only("POST", "/nowhere", [JSON, *TOO_LONG]), 404)
        self.assert_empty(self.head_only("PUT", "/records", [JSON, *TOO_LONG]), 405)

    # --- checks 2 to 8 of a single PUT -----------------------------------------------

    def test_pairs_in_a_put(self) -> None:
        self.api.put(self.pocket, "k", 1)
        good = f"/records/{self.pocket}/k"  # Its rank 1 is equal: check 8.
        payload = b64(b"x" * (MAX_PAYLOAD + 1))
        trace = {"traceparent": ""}
        shape = {"rank": 1.5, "payload": payload}
        base64 = {"rank": 1, "payload": "a"}
        big = {"rank": 1, "payload": payload}
        origin = {"rank": 1, "payload": "", "trace_context": trace}
        cases: list[tuple[str, str, Json, int, str]] = [
            ("2 before 6", good, shape, 400, "bad_request"),
            ("2, the range of the rank, before 6", good, big | {"rank": 2**63}, 400, "bad_request"),
            (
                "2, the shape of a trace, before 6",
                good,
                big | {"trace_context": {}},
                400,
                "bad_request",
            ),
            ("2 before 8", good, {"rank": 1, "payload": "", "more": 1}, 400, "bad_request"),
            ("4 before 6", "/records/a/x%2Fy", big, 400, "bad_request"),
            ("4 before 6, no slash", "/records/k", big, 400, "bad_request"),
            ("4 before 6, name rule", "/records/a/./k", big, 400, "bad_request"),
            ("5 before 8", good, base64, 400, "bad_request"),
            ("5 before 6", good, big | {"payload": payload + "a"}, 400, "bad_request"),
            ("6 before 7", good, big | {"trace_context": trace}, 413, "payload_too_large"),
            ("6 before 8", good, big, 413, "payload_too_large"),
            ("7 before 8", good, origin, 400, "bad_request"),
            ("8", good, {"rank": 1, "payload": ""}, 409, "equal_rank"),
        ]
        for name, target, body, status, code in cases:
            with self.subTest(name):
                self.assert_refused(self.put(target, body), status, code)
        with self.subTest("2, the content type, before 6"):
            self.assert_bad_request(self.put(good, big, []))

    # --- checks 2 to 8 of a batch ----------------------------------------------------

    def test_pairs_in_a_batch(self) -> None:
        """The later check fails in an earlier row, so the order of the rows would give
        the other answer."""
        by_check: dict[int, tuple[Json, int, str]] = {
            2: (SHAPE, 400, "bad_request"),
            4: (NAME, 400, "bad_request"),
            5: (BASE64, 400, "bad_request"),
            6: (PAYLOAD, 413, "payload_too_large"),
            7: (TRACE, 400, "bad_request"),
        }
        for first, (early, status, code) in by_check.items():
            for second, (late, _, _) in by_check.items():
                if second <= first:
                    continue
                with self.subTest(f"{first} before {second}"):
                    message = self.assert_refused(self.post(late, GOOD, early), status, code)
                    self.assertIn("records[2]" if first == 2 else "row 3", message)
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_the_first_bad_row_is_named(self) -> None:
        for bad in (SHAPE, NAME, BASE64, PAYLOAD, TRACE):
            with self.subTest(bad):
                reply = self.post(GOOD, bad, bad)
                message = self.assert_refused(
                    reply, *((413, "payload_too_large") if bad is PAYLOAD else (400, "bad_request"))
                )
                self.assertIn("records[1]" if bad is SHAPE else "row 2", message)

    def test_json_faults_name_the_first_bad_row_too(self) -> None:
        """Faults that a JSON reader finds by itself (the correction to O56)."""
        text = '{"pocket_key": "p", "record_key": "k", "rank": 1, "payload": ""}'
        for fault in (
            text.replace('"rank": 1', '"rank": -0'),
            text.replace('"rank": 1', '"rank": 1, "rank": 1'),
            text.replace('"rank": 1', '"rank": 1.0'),
            text.replace('"rank": 1', '"rank": 9223372036854775808'),
        ):
            with self.subTest(fault):
                body = f'{{"records": [{text}, {fault}]}}'.encode()
                reply = wire.request(self.service.address, "POST", "/records", body)
                self.assertIn("records[1]", self.assert_bad_request(reply))

    def test_too_many_rows_comes_after_2_and_before_4(self) -> None:
        self.assert_refused(self.post(*[GOOD] * (MAX_ROWS + 1)), 413, "too_many_rows")
        for bad in (NAME, BASE64, PAYLOAD, TRACE):
            with self.subTest(bad):
                reply = self.post(bad, *[GOOD] * MAX_ROWS)
                self.assert_refused(reply, 413, "too_many_rows")
        message = self.assert_bad_request(self.post(*[GOOD] * MAX_ROWS, SHAPE))
        self.assertIn(f"records[{MAX_ROWS}]", message)
        rows = [row(self.pocket, f"k{number}", 1) for number in range(MAX_ROWS)]
        self.assertEqual(self.post(*rows).status, 200)

    def test_a_refused_batch_applies_no_row(self) -> None:
        for bad in (SHAPE, NAME, BASE64, PAYLOAD, TRACE):
            self.assertIn(self.post(row(self.pocket, "k", 1), bad).status, (400, 413))
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")
        # An equal rank is no refusal of the batch, so check 8 stays with its row.
        self.assert_json(
            self.post(row(self.pocket, "k", 1), row(self.pocket, "k", 1)),
            {"outcomes": ["created", "equal_rank"]},
        )

    # --- pull and the lease actions --------------------------------------------------

    def test_a_refused_pull_claims_nothing(self) -> None:
        self.api.put(self.pocket, "k", 1)
        self.assert_bad_request(self.api.call("POST", "/consumers/c/pull", {"limit": "1"}))
        self.assert_empty(self.api.lease("c"), 204)

    def test_a_lease_action_checks_its_form_before_the_queue(self) -> None:
        for action, more in (
            ("ack", {"pocket_key": "p", "record_key": "k"}),
            ("nack", {"pocket_key": "p", "record_key": "k"}),
            ("renew", {}),
            ("release", {}),
        ):
            body = {"consumer_id": "c"} | more
            with self.subTest(action):
                target = f"/leases/{NEVER_ISSUED}/{action}"
                self.assert_refused(self.api.call("POST", target, body), 409, "lease_not_active")
                self.assert_bad_request(self.api.call("POST", target, body | {"more": 1}))
                wrong = f"/leases/{NEVER_ISSUED.upper()}/{action}"
                self.assert_bad_request(self.api.call("POST", wrong, body))

    def test_the_queue_judges_ack_and_nack_in_its_own_order(self) -> None:
        """Lease not active, not yours, record not held, mark conflict. A malformed key
        is no fault of its own."""
        self.api.publish(row(self.pocket, "k", 1))
        lease = self.batch(self.api.pull(self.consumer))["lease_id"]
        self.expiry(self.api.ack(lease, self.consumer, self.pocket, "k"))
        for pocket, key in ((self.pocket, "a/b"), ("", ""), (self.pocket, "x" * 1500), ("..", "k")):
            with self.subTest(pocket=pocket, key=key[:10]):
                self.assert_refused(
                    self.api.nack(NEVER_ISSUED, self.consumer, pocket, key), 409, "lease_not_active"
                )
                self.assert_refused(
                    self.api.nack(lease, "other", pocket, key), 403, "lease_not_yours"
                )
                self.assert_refused(
                    self.api.nack(lease, self.consumer, pocket, key), 404, "record_not_held"
                )
        self.assert_refused(self.api.nack(lease, "other", self.pocket, "k"), 403, "lease_not_yours")
        self.assert_refused(
            self.api.nack(lease, self.consumer, self.pocket, "k"), 409, "mark_conflict"
        )

    # --- limits ----------------------------------------------------------------------

    def test_the_payload_limit_counts_decoded_bytes_alone(self) -> None:
        trace = {"traceparent": "x" * 128, "tracestate": "y" * 512}
        just = self.api.put(self.pocket, "k", 1, b"x" * MAX_PAYLOAD, trace)
        self.assert_outcome(just, "created")
        over = self.api.put(self.pocket, "k", 2, b"x" * (MAX_PAYLOAD + 1), trace)
        self.assert_refused(over, 413, "payload_too_large")
        over = self.api.publish(row(self.pocket, "k", 2, b"x" * (MAX_PAYLOAD + 1)))
        self.assert_refused(over, 413, "payload_too_large")

    def test_a_trace_context_counts_toward_the_body(self) -> None:
        trace = {"traceparent": "x" * 128, "tracestate": "y" * 512}
        rows = [row(self.pocket, f"k{number}", 1, b"", trace) for number in range(MAX_ROWS)]
        self.assertGreater(len(dump({"records": rows})), MAX_BODY)
        self.assert_refused(self.api.publish(*rows), 413, "body_too_large")
        self.assertEqual(self.api.publish(*rows[:1]).status, 200)


class DefaultLimits(ServedCase):
    """The limits that hold when no flag is given."""

    def test_the_default_limits(self) -> None:
        mebibyte = 1024 * 1024
        self.assert_outcome(self.api.put(self.pocket, "k", 1, b"x" * mebibyte), "created")
        over = self.api.put(self.pocket, "k", 2, b"x" * (mebibyte + 1))
        self.assert_refused(over, 413, "payload_too_large")
        rows = [row(self.pocket, f"k{number}", 2) for number in range(1000)]
        self.assertEqual(len(self.json(self.api.publish(*rows))["outcomes"]), 1000)
        self.assert_refused(self.api.publish(*rows, rows[0]), 413, "too_many_rows")
        batch = self.batch(self.api.pull(self.consumer, 1000))
        self.assertEqual(len(batch["records"]), 100)
        target = "/records/p/k"
        with wire.Connection(self.service.address) as connection:
            connection.send(
                wire.head("PUT", target, [JSON, ("content-length", str(16 * mebibyte + 1))])
            )
            self.assert_refused(connection.read_reply(), 413, "body_too_large")


if __name__ == "__main__":
    unittest.main()
