"""`docs/reference/http-api.md`: "Field encodings", "Names in the PUT path", "Trace
context"."""

import itertools
import unicodedata
import unittest
from typing import Any

import wire
from api import b64, dump, row, version
from case import ServedCase
from wire import JSON, Reply

NEVER_ISSUED = "019a5d3b-6c40-74c3-98c4-dc0c0c073800"
NAME_LIMIT = 1024  # UTF-8 bytes of `pocket_key/record_key`

# For each route: a target and a correct body.
BODIES: dict[str, tuple[str, str, dict[str, Any]]] = {
    "put": ("PUT", "/records/p/k", {"rank": 1, "payload": ""}),
    "pull": ("POST", "/consumers/c/pull", {"limit": 0}),
    "ack": (
        "POST",
        f"/leases/{NEVER_ISSUED}/ack",
        {"consumer_id": "c", "pocket_key": "p", "record_key": "k"},
    ),
    "nack": (
        "POST",
        f"/leases/{NEVER_ISSUED}/nack",
        {"consumer_id": "c", "pocket_key": "p", "record_key": "k"},
    ),
    "renew": ("POST", f"/leases/{NEVER_ISSUED}/renew", {"consumer_id": "c"}),
    "release": ("POST", f"/leases/{NEVER_ISSUED}/release", {"consumer_id": "c"}),
}
ROW = {"pocket_key": "p", "record_key": "k", "rank": 1, "payload": ""}


class Fields(ServedCase):
    _ranks = itertools.count(1)

    def send(
        self, method: str, target: str, body: bytes, headers: list[wire.Header] | None = None
    ) -> Reply:
        return wire.request(self.service.address, method, target, body, headers)

    def only_record(self) -> dict[str, Any]:
        """Pull one record, which must be the only one in line, and name its pocket."""
        batch = self.batch(self.api.pull(f"reader-{self.pocket}"))
        self.assertEqual(len(batch["records"]), 1, batch)
        found = {"pocket_key": batch["pocket_key"]} | batch["records"][0]
        self.api.ack(
            batch["lease_id"], f"reader-{self.pocket}", batch["pocket_key"], found["record_key"]
        )
        self.api.release(batch["lease_id"], f"reader-{self.pocket}")
        return found

    def assert_stored(self, outcome: str) -> None:
        """Tests share some pockets, so either of the two is right for a new record."""
        self.assertIn(outcome, ("created", "new_key"))

    # --- the shape of a body ---------------------------------------------------------

    def test_every_body_refuses_a_wrong_set_of_fields(self) -> None:
        for route, (method, target, good) in BODIES.items():
            faulty = {"unknown": good | {"more": 1}}
            faulty |= {f"no {name}": _without(good, name) for name in good}
            faulty |= {f"null {name}": good | {name: None} for name in good}
            faulty |= {f"list {name}": good | {name: [good[name]]} for name in good}
            for fault, body in faulty.items():
                with self.subTest(route, fault=fault):
                    self.assert_bad_request(self.send(method, target, dump(body)))

    def test_every_body_refuses_a_repeated_field(self) -> None:
        for route, (method, target, good) in BODIES.items():
            for name in good:
                with self.subTest(route, field=name):
                    text = dump(good).decode()
                    twice = text[:-1] + f', "{name}": {dump(good[name]).decode()}' + "}"
                    self.assert_bad_request(self.send(method, target, twice.encode()))

    def test_a_repeated_field_in_disguise(self) -> None:
        body = rb'{"rank": 1, "payload": "", "ran\u006b": 2}'
        self.assert_bad_request(self.send("PUT", "/records/p/k", body))

    def test_every_body_refuses_what_is_not_one_json_object(self) -> None:
        for route, (method, target, good) in BODIES.items():
            text = dump(good)
            for body in (
                b"",
                b" ",
                b"null",
                b"1",
                b'"text"',
                b"[]",
                b"[" + text + b"]",
                text[:-1],
                text + b"x",
                text + text,
                text[:-1] + b",}",
                b"\xef\xbb\xbf" + text,  # O61: a byte order mark is not JSON
                text.replace(b'"', b"'"),
            ):
                with self.subTest(route, body=body):
                    self.assert_bad_request(self.send(method, target, body))

    def test_space_around_the_json_is_fine(self) -> None:
        body = b' \r\n\t{ "limit" : 0 }\n '
        self.assert_outcome(self.send("POST", "/consumers/c/pull", body), "nothing_claimed")

    def test_post_records_refuses_a_wrong_shape(self) -> None:
        good = dict(ROW)
        bodies: dict[str, Any] = {
            "no rows": {"records": []},
            "no field": {},
            "null": {"records": None},
            "object": {"records": good},
            "unknown beside": {"records": [good], "more": 1},
            "row is a list": {"records": [[good]]},
            "row is null": {"records": [good, None]},
            "unknown in a row": {"records": [good, good | {"more": 1}]},
        }
        bodies |= {f"row without {name}": {"records": [_without(good, name)]} for name in good}
        bodies |= {f"row with null {name}": {"records": [good | {name: None}]} for name in good}
        for fault, body in bodies.items():
            with self.subTest(fault):
                self.assert_bad_request(self.send("POST", "/records", dump(body)))
        repeated = b'{"records": [' + dump(ROW)[:-1] + b', "rank": 1}]}'
        self.assert_bad_request(self.send("POST", "/records", repeated))

    def test_text_that_is_not_utf_8(self) -> None:
        for text in (rb'"\ud800"', b'"\xff"', b'"\xc0\xaf"', b'"a\nb"'):
            with self.subTest(text):
                body = (
                    b'{"records": [{"pocket_key": "p", "record_key": '
                    + text
                    + b', "rank": 1, "payload": ""}]}'
                )
                self.assert_bad_request(self.send("POST", "/records", body))

    # --- rank and limit --------------------------------------------------------------

    def test_ranks_at_the_bounds(self) -> None:
        for rank in (-(2**63), -1, 0, 2**63 - 1):
            with self.subTest(rank):
                self.assertEqual(self.api.put(self.pocket, f"k{rank}", rank).status, 200)
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual([r["rank"] for r in batch["records"]], [-(2**63), -1, 0, 2**63 - 1])

    def test_rank_forms_that_are_refused(self) -> None:
        for rank in (
            "9223372036854775808",
            "-9223372036854775809",
            "1" + "0" * 400,
            "1.0",
            "1.5",
            "1e3",
            "1E3",
            "-0",
            "-0.0",
            "+1",
            "01",
            '"1"',
            "true",
            "null",
        ):
            with self.subTest(rank):
                one = f'{{"rank": {rank}, "payload": ""}}'
                self.assert_bad_request(self.send("PUT", "/records/p/k", one.encode()))
                many = '{"records": [' + dump(ROW).decode().replace('"rank": 1', f'"rank": {rank}')
                many += "]}"
                self.assert_bad_request(self.send("POST", "/records", many.encode()))

    def test_limit_forms_that_are_refused(self) -> None:
        for limit in (
            "9223372036854775808",
            "-9223372036854775809",
            "1.0",
            "1e1",
            '"1"',
            "true",
            "-0",  # O62: refused as it is for a rank
        ):
            with self.subTest(limit):
                body = f'{{"limit": {limit}}}'.encode()
                self.assert_bad_request(self.send("POST", "/consumers/c/pull", body))

    # --- payload ---------------------------------------------------------------------

    def test_payloads_come_back_whole(self) -> None:
        for size in (0, 1, 2, 3):
            self.api.put(self.pocket, f"k{size}", 1, b"\xfb" * size)
        self.api.put(self.pocket, "all bytes", 1, bytes(range(256)))
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual(
            [r["payload"] for r in batch["records"]],
            ["", "+w==", "+/s=", "+/v7", b64(bytes(range(256)))],
        )

    def test_payloads_that_are_not_standard_base64(self) -> None:
        for payload in (
            "aGVsbG8",  # no padding
            "aGVsbG8==",
            "a",
            "=",
            "====",
            "-_v7",  # the URL alphabet
            "aGVs\nbG8=",
            " aGVsbG8=",
            "aGVsbG8= ",
            "AB==",  # pad bits that are not zero (O27)
            "AAB=",
            "AA==AAAA",
            "aGVé",
        ):
            with self.subTest(payload):
                body = {"rank": 1, "payload": payload}
                self.assert_bad_request(self.send("PUT", "/records/p/k", dump(body)))
                rows = {"records": [ROW | {"payload": payload}]}
                self.assert_bad_request(self.send("POST", "/records", dump(rows)))

    # --- lease ids and consumer ids --------------------------------------------------

    def test_lease_ids_with_the_right_form_reach_the_queue(self) -> None:
        for lease in (
            NEVER_ISSUED,
            "00000000-0000-0000-0000-000000000000",
            "ffffffff-ffff-ffff-ffff-ffffffffffff",
            "f47ac10b-58cc-4372-a567-0e02b2c3d479",  # version 4
            "019a5d3b-6c40-74c3-18c4-dc0c0c073800",  # another variant (O24)
        ):
            with self.subTest(lease):
                self.assert_refused(self.api.renew(lease, "c"), 409, "lease_not_active")

    def test_lease_ids_with_another_form(self) -> None:
        for lease in (
            NEVER_ISSUED.upper(),
            NEVER_ISSUED.replace("-", ""),
            NEVER_ISSUED.replace("-", "%2D"),  # O54
            NEVER_ISSUED[:-1],
            NEVER_ISSUED + "0",
            NEVER_ISSUED.replace("a", "g"),
            "019a5d3b6-c40-74c3-98c4-dc0c0c073800",
            "x",
            "",  # O37
        ):
            for action in ("ack", "nack", "renew", "release"):
                with self.subTest(action, lease=lease):
                    _, _, body = BODIES[action]
                    reply = self.send("POST", f"/leases/{lease}/{action}", dump(body))
                    self.assert_bad_request(reply)

    def test_consumer_ids_of_every_kind(self) -> None:
        """A path segment, and the id that it stands for (O2)."""
        for segment, consumer in (
            ("", ""),
            ("%2F", "/"),
            ("a%2fb", "a/b"),
            ("%00", "\0"),
            ("a%0D%0Ab", "a\r\nb"),
            ("a+b", "a+b"),
            ("a%20b", "a b"),
            ("%41%62", "Ab"),
            ("a%252Fb", "a%2Fb"),
            ("ol%C3%A9", "ol\u00e9"),
            (".", "."),
            ("..", ".."),
            ("%F0%9F%8E%B0", "\U0001f3b0"),
            ("x" * 2000, "x" * 2000),
        ):
            with self.subTest(segment[:20]):
                self.api.put(self.pocket, "k", 1)
                pulled = self.send("POST", f"/consumers/{segment}/pull?a=/b", b'{"limit": 1}')
                lease = self.batch(pulled)["lease_id"]
                shown = self.api.call("GET", f"/consumers/{segment}/lease?a=/b")
                self.assertEqual(self.held(shown)["lease_id"], lease)
                # The id in a body is the decoded one.
                self.assertEqual(self.api.release(lease, consumer).status, 200)

    def test_consumer_ids_with_a_bad_escape(self) -> None:
        for segment in ("%", "%2", "%GG", "a%zzb", "%FF", "%C3", "%C0%AF", "%ED%A0%80"):
            with self.subTest(segment):
                target = f"/consumers/{segment}"
                self.assert_bad_request(self.send("POST", f"{target}/pull", b'{"limit": 1}'))
                self.assert_bad_request(self.api.call("GET", f"{target}/lease"))

    # --- names in a body -------------------------------------------------------------

    def test_names_that_the_rules_allow(self) -> None:
        for pocket, key in (
            ("tenant-a", "k"),
            ("my-bucket/2026/invoices", "receipt.pdf"),
            ("a b", "..."),
            (".a", "a."),
            ("a", "x%2Fy"),
            ("tab\there", "\x7f"),
            ("ol\u00e9", "\U0001f3b0"),
            ("p" * (NAME_LIMIT - 2), "k"),
            ("p", "\u00e9" * ((NAME_LIMIT - 2) // 2)),
        ):
            with self.subTest(pocket=pocket[:20], key=key[:20]):
                reply = self.api.publish(row(pocket, key, next(self._ranks)))
                self.assert_stored(self.json(reply)["outcomes"][0])
                found = self.only_record()
                self.assertEqual((found["pocket_key"], found["record_key"]), (pocket, key))

    def test_names_are_not_normalised(self) -> None:
        composed, decomposed = (unicodedata.normalize(form, "ol\u00e9") for form in ("NFC", "NFD"))
        rows = [row(self.pocket, name, 1) for name in (composed, decomposed, composed.upper())]
        self.assert_json(self.api.publish(*rows), {"outcomes": ["created", "new_key", "new_key"]})

    def test_names_that_break_a_rule(self) -> None:
        for pocket, key in (
            ("", "k"),
            ("p", ""),
            ("/p", "k"),
            ("p/", "k"),
            ("p//q", "k"),
            (".", "k"),
            ("..", "k"),
            ("p/./q", "k"),
            ("p/..", "k"),
            ("p", "."),
            ("p", ".."),
            ("p", "a/b"),
            ("p", "/"),
            ("p\0", "k"),
            ("p\r", "k"),
            ("p\n/q", "k"),
            ("p", "\0"),
            ("p", "k\r"),
            ("p", "k\n"),
            ("p" * (NAME_LIMIT - 1), "k"),
            ("p", "\u00e9" * (NAME_LIMIT // 2)),
        ):
            with self.subTest(pocket=pocket[:20], key=key[:20]):
                message = self.assert_bad_request(self.api.publish(row(pocket, key, 1)))
                self.assertIn("row 1", message)
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_messages_quote_the_names_and_cut_a_long_one(self) -> None:
        self.api.put("the-pocket", "the-key", 1)
        message = self.assert_refused(self.api.put("the-pocket", "the-key", 1), 409, "equal_rank")
        self.assertIn("the-pocket", message)
        self.assertIn("the-key", message)
        self.assertNotIn("the-pocket/the-key", message)  # Each on its own.
        long = "x" + "\u00e9" * 1500  # 3001 bytes; byte 1024 is inside a character
        message = self.assert_bad_request(self.api.publish(row(long, "k", 1)))
        self.assertIn("x" + "\u00e9" * 511, message)
        self.assertNotIn("\u00e9" * 512, message)
        self.assertNotIn("\ufffd", message)
        self.assertIn("3001", message)

    # --- names in the path -----------------------------------------------------------

    def test_names_in_the_path(self) -> None:
        for path, pocket, key in (
            ("my-bucket/2026/receipt.pdf", "my-bucket/2026", "receipt.pdf"),
            ("a/x%252Fy", "a", "x%2Fy"),
            ("a/k?rank=9", "a", "k"),
            ("a/k?next=b/c", "a", "k"),
            ("a/k%3Fb", "a", "k?b"),
            ("a/k%23b", "a", "k#b"),
            ("a/k%25", "a", "k%"),
            ("a%20b/c+d", "a b", "c+d"),
            ("ol%C3%A9/%f0%9f%8e%b0", "ol\u00e9", "\U0001f3b0"),
            ("%61/%6B", "a", "k"),
            ("a/...", "a", "..."),
            ("healthz/pull", "healthz", "pull"),
        ):
            with self.subTest(path):
                body = dump(version(next(self._ranks)))
                reply = self.send("PUT", f"/records/{path}", body)
                self.assert_stored(self.json(reply)["outcome"])
                found = self.only_record()
                self.assertEqual((found["pocket_key"], found["record_key"]), (pocket, key))

    def test_paths_that_name_no_record(self) -> None:
        for path in (
            "",
            "k1",
            "a/x%2Fy",
            "a/x%2fy",
            "a%2Fb/k",
            "a%2Fk",
            "a/",
            "/k",
            "/",
            "a//k",
            "a/./b",
            "a/../b",
            "../healthz",
            "./a/k",
            "a/.",
            "a/..",
            "a/%2E",
            "a/%2e%2E",
            "%2e/k",
            "a/%GG",
            "a/%",
            "a/k%2",
            "%zz/k",
            "a/%FF",
            "a/%C0%AF",
            "a/%ED%A0%80",
            "a/%00",
            "a/%0D",
            "a%0A/k",
            "a/" + "k" * (NAME_LIMIT - 1),
            "k1?a/b",
        ):
            with self.subTest(path[:30]):
                self.assert_bad_request(self.send("PUT", f"/records/{path}", dump(version(1))))
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_a_raw_fragment_mark_is_refused(self) -> None:
        """O63: no HTTP/1.1 request target holds one, so the reply has no JSON."""
        target = f"/records/{self.pocket}/k#b"
        self.assert_empty(self.send("PUT", target, dump(version(1))), 400)
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_the_longest_name_in_a_path(self) -> None:
        # The limit is on the decoded name, so the path may be three times as long.
        key = "\u00e9" * ((NAME_LIMIT - 2) // 2)
        reply = self.api.put("p", key, next(self._ranks))
        self.assert_stored(self.json(reply)["outcome"])
        self.assertEqual(self.only_record()["record_key"], key)

    # --- trace context ---------------------------------------------------------------

    def test_trace_contexts_that_come_back_unchanged(self) -> None:
        every_character = "".join(map(chr, range(0x20, 0x7F)))
        for number, trace in enumerate(
            (
                {"traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"},
                {"traceparent": "not W3C at all"},
                {"traceparent": " "},
                {"traceparent": every_character, "tracestate": "\t" + every_character},
                {"traceparent": "x" * 128, "tracestate": "y" * 512},
                {"traceparent": "x", "tracestate": ""},
                None,
            )
        ):
            with self.subTest(number):
                pocket = f"{self.pocket}/{number}"
                body = version(1, b"same") | {"trace_context": trace}
                self.assert_outcome(
                    self.send("PUT", f"/records/{pocket}/put", dump(body)), "created"
                )
                rows = [row(pocket, "post", 1, b"same") | {"trace_context": trace}]
                self.assert_json(
                    self.send("POST", "/records", dump({"records": rows})),
                    {"outcomes": ["new_key"]},
                )
                batch = self.batch(self.api.pull(f"{self.consumer}-{number}"))
                expected = {"rank": 1, "payload": b64(b"same")}
                if trace is not None:
                    expected["trace_context"] = trace
                self.assertEqual(
                    batch["records"],
                    [{"record_key": "put"} | expected, {"record_key": "post"} | expected],
                )

    def test_trace_contexts_that_are_refused(self) -> None:
        for trace in (
            {},
            [],
            "00-a-b-01",
            1,
            {"tracestate": "a=b"},
            {"traceparent": None},
            {"traceparent": 1},
            {"traceparent": "x", "tracestate": None},
            {"traceparent": "x", "tracestate": ["a=b"]},
            {"traceparent": "x", "baggage": "a=b"},
            {"traceparent": ""},
            {"traceparent": "x" * 129},
            {"traceparent": "a\tb"},
            {"traceparent": "a\nb"},
            {"traceparent": "a\x7f"},
            {"traceparent": "\x1f"},
            {"traceparent": "ol\u00e9"},
            {"traceparent": "x", "tracestate": "y" * 513},
            {"traceparent": "x", "tracestate": "a\nb"},
            {"traceparent": "x", "tracestate": "\x7f"},
            {"traceparent": "x", "tracestate": "\u00e9"},
        ):
            with self.subTest(trace):
                body = version(1) | {"trace_context": trace}
                self.assert_bad_request(self.send("PUT", "/records/p/k", dump(body)))
                rows = {"records": [ROW | {"trace_context": trace}]}
                self.assert_bad_request(self.send("POST", "/records", dump(rows)))
        twice = (
            b'{"rank": 1, "payload": "", "trace_context": {"traceparent": "x", "traceparent": "x"}}'
        )
        self.assert_bad_request(self.send("PUT", "/records/p/k", twice))
        self.assert_outcome(self.api.pull(self.consumer), "no_pocket")

    def test_trace_headers_are_ignored(self) -> None:
        headers = [
            JSON,
            ("traceparent", "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"),
            ("tracestate", "a=b"),
            ("baggage", "c=d"),
        ]
        reply = self.send("PUT", f"/records/{self.pocket}/k", dump(version(1)), headers)
        self.assert_outcome(reply, "created")
        self.assertNotIn("trace_context", self.only_record())

    def test_a_publish_without_a_trace_context_inherits_none(self) -> None:
        trace = {"traceparent": "first"}
        self.api.put(self.pocket, "k", 1, b"", trace)
        self.assert_outcome(self.api.put(self.pocket, "k", 2), "superseded")  # Queued.
        batch = self.batch(self.api.pull(self.consumer))
        self.assertEqual(batch["records"], [{"record_key": "k", "rank": 2, "payload": ""}])
        self.api.put(self.pocket, "k", 3, b"", trace)  # Deferred behind the held one.
        self.api.put(self.pocket, "k", 4)
        self.assertEqual(
            self.held(self.api.lease(self.consumer))["records"],
            [{"record_key": "k", "rank": 2, "payload": "", "mark": "unsettled"}],
        )
        self.api.release(batch["lease_id"], self.consumer)
        found = self.only_record()
        self.assertEqual(
            found, {"pocket_key": self.pocket, "record_key": "k", "rank": 4, "payload": ""}
        )

    # --- content type ----------------------------------------------------------------

    def test_content_types(self) -> None:
        """O23 and O39: exactly one, `application/json`, with UTF-8 or nothing."""
        good = (
            "application/json",
            "Application/JSON",
            "application/json; charset=utf-8",
            "application/json;charset=UTF-8",
            'application/json ; Charset="utf-8"',
            "application/json\t;\tcharset=utf-8",
        )
        bad = (
            "",
            "text/json",
            "text/plain",
            "application/jsonx",
            "application/problem+json",
            "application/x-www-form-urlencoded",
            "application/json;",
            "application/json; charset=utf-8;",
            "application/json; charset=latin-1",
            "application/json; charset=",
            "application/json; charset",
            "application/json; charset=utf-8; charset=utf-8",
            "application/json; version=1",
            "application/json, application/json",
        )
        for value in good:
            with self.subTest(value):
                reply = self._pull_as([("content-type", value)])
                self.assert_outcome(reply, "nothing_claimed")
        for value in bad:
            with self.subTest(value):
                self.assert_bad_request(self._pull_as([("content-type", value)]))
        self.assert_bad_request(self._pull_as([]))
        self.assert_bad_request(self._pull_as([JSON, JSON]))
        self.assert_outcome(self._pull_as([("CONTENT-TYPE", JSON[1])]), "nothing_claimed")

    def test_every_route_with_a_body_wants_the_content_type(self) -> None:
        bodies = BODIES | {"post": ("POST", "/records", {"records": [ROW]})}
        for route, (method, target, body) in bodies.items():
            with self.subTest(route):
                self.assert_bad_request(self.send(method, target, dump(body), []))

    def _pull_as(self, headers: list[wire.Header]) -> Reply:
        return self.send("POST", "/consumers/c/pull", b'{"limit": 0}', headers)


def _without(fields: dict[str, Any], name: str) -> dict[str, Any]:
    return {key: value for key, value in fields.items() if key != name}


if __name__ == "__main__":
    unittest.main()
