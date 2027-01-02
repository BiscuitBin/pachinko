"""`docs/reference/configuration.md`: "Service flags" and the start failures."""

import re
import socket
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import override

import wire
from api import Api, row
from case import Checks, FreshCase
from program import ANY_PORT, PROGRAM, Program, poll, serve

AT_ONCE = 4  # programs started side by side
TOO_BIG = str(2**63)
TOO_SMALL = str(-(2**63) - 1)

SPECIFICATION_FLAGS = {  # in the order of the specification, each with its minimum
    "--max-consecutive-expiries": 1,
    "--max-pull-batch": 1,
    "--lease-ttl-ms": 0,
    "--discard-ttl-ms": 0,
    "--dead-letter-ttl-ms": 0,
}
SERVICE_FLAGS = {
    "--max-batch-rows": 1,
    "--max-payload-bytes": 1,
    "--request-timeout-ms": 1,
    "--shutdown-grace-ms": 0,
    "--sweep-ms": 1,
}
NUMERIC_FLAGS = [*SPECIFICATION_FLAGS, *SERVICE_FLAGS, "--max-body-bytes"]


# A word that the message must name, and the arguments.
Case = tuple[str, tuple[str, ...]]


@dataclass(frozen=True)
class Ended:
    status: int
    stdout: str
    stderr: str


def run(*arguments: str) -> Ended:
    """Run `pachinko` with arguments that must not start the service."""
    program = Program([*PROGRAM, *arguments])
    address = program.address()
    if address is not None:
        program.kill()
        raise AssertionError(f"{arguments} started the service")
    return Ended(program.wait(), program.stdout.text(), program.stderr.text())


class StartFailures(Checks):
    def assert_failures(self, prefix: str, cases: list[Case]) -> None:
        with ThreadPoolExecutor(AT_ONCE) as pool:
            results = pool.map(lambda case: self._run_case(case[1]), cases)
            for (named, arguments), ended in zip(cases, results, strict=True):
                with self.subTest(" ".join(arguments)):
                    if isinstance(ended, AssertionError):
                        raise ended
                    self.assertEqual(ended.status, 1, ended)
                    self.assertEqual(ended.stdout, "", ended)
                    self.assertTrue(
                        any(line.startswith(prefix) for line in ended.stderr.splitlines()), ended
                    )
                    self.assertIn(named, ended.stderr)

    def _run_case(self, arguments: tuple[str, ...]) -> Ended | AssertionError:
        try:
            return run(*arguments)
        except AssertionError as error:
            return error

    def test_usage_errors(self) -> None:
        start = ("serve", *ANY_PORT)
        cases: list[Case] = [
            ("--no-such-flag", (*start, "--no-such-flag", "1")),
            ("--SWEEP-MS", (*start, "--SWEEP-MS", "5")),
            ("--sweep-ms", (*start, "--sweep-ms")),
            ("--sweep-ms", (*start, "--sweep-ms=")),
            ("--sweep-ms", (*start, "--sweep-ms", "")),
            ("--sweep-ms", (*start, "--sweep-ms", "abc", "--sweep-ms", "5")),  # O52
            ("--log-level", (*start, "--log-level", "INFO")),
            ("--log-level", (*start, "--log-level", "loud")),
            ("extra", (*start, "extra")),
            ("", ANY_PORT),  # No subcommand.
            ("", ("start", *ANY_PORT)),
            ("", ("--sweep-ms", "5", "serve", *ANY_PORT)),  # O64: flags follow `serve`
        ]
        cases += [
            ("--sweep-ms", (*start, "--sweep-ms", text)) for text in ("1.5", "+5", "1s", " 5")
        ]
        self.assert_failures("pachinko: usage:", cases)

    def test_an_argument_that_is_no_text(self) -> None:
        for arguments in (("--sweep-ms", "\udcff"), ("\udcff",)):  # The byte 0xFF.
            with self.subTest(arguments):
                ended = run("serve", *ANY_PORT, *arguments)
                self.assertEqual((ended.status, ended.stdout), (1, ""), ended)
                self.assertRegex(ended.stderr, r"(?m)^pachinko: usage:")

    def test_numbers_out_of_range(self) -> None:
        start = ("serve", *ANY_PORT)
        cases: list[Case] = [
            (flag, (*start, flag, value))
            for flag in NUMERIC_FLAGS
            for value in (TOO_BIG, TOO_SMALL)
        ]
        cases += [(flag, (*start, flag, str(least - 1))) for flag, least in SERVICE_FLAGS.items()]
        self.assert_failures("pachinko: usage:", cases)

    def test_the_least_body_limit_follows_the_payload_limit(self) -> None:
        start = ("serve", *ANY_PORT)
        self.assert_failures(
            "pachinko: usage:",
            [
                ("--max-body-bytes", (*start, "--max-body-bytes", "1398193")),
                (
                    "--max-body-bytes",
                    (*start, "--max-payload-bytes", "4", "--max-body-bytes", "97"),
                ),
                ("", (*start, "--max-payload-bytes", "16777216")),  # Either flag is at fault.
            ],
        )

    def test_addresses(self) -> None:
        """O50: a literal address and a port."""
        self.assert_failures(
            "pachinko: usage:",
            [
                ("--listen", ("serve", "--listen", address))
                for address in (
                    "localhost:0",
                    "127.0.0.1",
                    "127.0.0.1:",
                    ":0",
                    "127.1:0",
                    "256.0.0.1:0",
                    "127.0.0.1:65536",
                    "127.0.0.1:-1",
                    "::1:0",
                    "[::1]",
                    "[::1%lo0]:0",
                )
            ],
        )

    def test_values_that_the_specification_refuses(self) -> None:
        start = ("serve", *ANY_PORT)
        cases: list[Case] = [
            ("", (*start, flag, str(least - 1))) for flag, least in SPECIFICATION_FLAGS.items()
        ]
        cases.append(("", (*start, "--max-pull-batch=-5")))
        self.assert_failures("pachinko: invalid configuration:", cases)

    def test_all_broken_bounds_are_listed_in_order(self) -> None:
        """Given in another order than the specification's."""
        for broken in (list(SPECIFICATION_FLAGS), ["--max-pull-batch", "--discard-ttl-ms"]):
            with self.subTest(broken):
                arguments = [
                    word
                    for flag in reversed(broken)
                    for word in (flag, str(SPECIFICATION_FLAGS[flag] - 1))
                ]
                ended = run("serve", *ANY_PORT, *arguments)
                self.assertEqual((ended.status, ended.stdout), (1, ""), ended)
                message = ended.stderr[ended.stderr.index("pachinko: invalid configuration:") :]
                self.assertEqual(_bounds_named(message), broken, message)

    def test_a_usage_error_comes_before_an_invalid_configuration(self) -> None:
        """O26."""
        bad = ("serve", *ANY_PORT, "--max-pull-batch", "0")
        self.assert_failures(
            "pachinko: usage:",
            [("--sweep-ms", (*bad, "--sweep-ms", "0")), ("--nope", (*bad, "--nope"))],
        )

    def test_an_address_in_use(self) -> None:
        with socket.create_server(("127.0.0.1", 0)) as taken:
            ended = run("serve", "--listen", f"127.0.0.1:{taken.getsockname()[1]}")
        self.assertEqual((ended.status, ended.stdout), (1, ""), ended)
        self.assertRegex(ended.stderr, r"(?m)^pachinko: ")
        self.assertNotIn("pachinko: usage:", ended.stderr)
        self.assertNotIn("pachinko: invalid configuration:", ended.stderr)

    def test_help(self) -> None:
        for arguments in (
            ("--help",),
            ("-h",),
            ("serve", *ANY_PORT, "--help"),
            ("serve", *ANY_PORT, "-h"),
        ):
            with self.subTest(arguments):
                ended = run(*arguments)
                self.assertEqual(ended.status, 0, ended)
                self.assertIn("serve", ended.stdout)


# The text that names a bound is open, so any of its three names will do (O65).
BOUND_NAMES = {
    flag: re.compile(rf"{flag}|{flag.removesuffix('-ms').strip('-').replace('-', '_')}|{bound}")
    for flag, bound in {
        "--max-consecutive-expiries": "expiry_limit_positive|ExpiryLimitPositive",
        "--max-pull-batch": "pull_batch_positive|PullBatchPositive",
        "--lease-ttl-ms": "lease_ttl_non_negative|LeaseTtlNonNegative",
        "--discard-ttl-ms": "discard_ttl_non_negative|DiscardTtlNonNegative",
        "--dead-letter-ttl-ms": "dead_letter_ttl_non_negative|DeadLetterTtlNonNegative",
    }.items()
}


def _bounds_named(message: str) -> list[str]:
    """The flags whose bound the message names, in the order of the message."""
    found = {flag: name.search(message) for flag, name in BOUND_NAMES.items()}
    places = {flag: match.start() for flag, match in found.items() if match is not None}
    return sorted(places, key=lambda flag: places[flag])


class Starts(FreshCase):
    """Flags that the service starts with, and that take effect."""

    @override
    def setUp(self) -> None:
        """Each test starts the service with its own flags."""

    def test_the_least_values(self) -> None:
        flags = [
            word
            for flag, least in (SPECIFICATION_FLAGS | SERVICE_FLAGS).items()
            if flag != "--request-timeout-ms"  # At 1 ms every request could time out.
            for word in (flag, str(least))
        ]
        self.start(*flags, "--max-body-bytes", "94")  # ceil(1 / 3) * 4 + 90
        self.assert_empty(self.api.call("GET", "/readyz"), 204)

    def test_the_last_value_of_a_repeated_flag_counts(self) -> None:
        self.start(
            "--max-pull-batch", "0", "--max-pull-batch=2", "--sweep-ms", "0", "--sweep-ms", "05"
        )
        self.api.publish(*(row("p", f"k{number}", 1) for number in range(3)))
        self.assertEqual(len(self.batch(self.api.pull("c"))["records"]), 2)

    def test_the_least_body_limit(self) -> None:
        self.start("--max-body-bytes", "1398194")
        self.assert_empty(self.api.call("GET", "/readyz"), 204)

    def test_ipv6(self) -> None:
        self.start("--listen", "[::1]:0")
        self.assertEqual(self.service.address[0], "::1")
        self.assertEqual(self.api.call("GET", "/healthz").body, b"ok")

    def test_standard_output_holds_the_address_alone(self) -> None:
        self.start("--log-level", "trace")
        self.api.put("p", "k", 1)
        self.api.call("GET", "/nowhere")
        self.service.stop()
        host, port = self.service.address
        self.assertEqual(host, "127.0.0.1")
        self.assertNotEqual(port, 0)
        self.assertEqual(self.service.program.stdout.text(), f"listening on {host}:{port}")


class Logs(Checks):
    """What the log says at each level, and what it must never say (O40)."""

    SECRETS = ("aHVzaC1odXNo", "hush-hush", "secret-parent", "secret-state")

    def log_at(self, level: str) -> str:
        service = serve("--log-level", level)
        self.addCleanup(service.discard)
        api = Api(service.address)
        trace = {"traceparent": "secret-parent", "tracestate": "secret-state"}
        consumer = "evil\nfake line\r\n" + "x" * 1000
        api.put("logged-pocket", "k", 1, b"hush-hush", trace)
        api.put("logged-pocket", "k", 1, b"hush-hush", trace)
        lease = self.batch(api.pull(consumer))["lease_id"]
        api.ack(lease, consumer, "logged-pocket", "k")
        api.lease(consumer)
        api.release(lease, consumer)
        wire.request(service.address, "PUT", "/records/p/k", b'{"payload": "aHVzaC1odXNo"}')
        service.stop()
        return service.program.stderr.text()

    def test_no_level_shows_a_payload_or_a_trace_context(self) -> None:
        lines = {}
        for level in ("error", "warn", "info", "debug", "trace"):
            with self.subTest(level):
                log = self.log_at(level)
                lines[level] = len(log.splitlines())
                for secret in self.SECRETS:
                    self.assertNotIn(secret, log)
                self.assertNotRegex(log, r"(?m)^fake line")
                self.assertNotIn("x" * 129, log)
                if level not in ("debug", "trace"):
                    self.assertNotIn("logged-pocket", log)
        # Requests log at debug, and `log_at` sends seven. O69: one line for each.
        self.assertGreaterEqual(lines["debug"], lines["info"] + 7)

    def test_a_tick_is_logged_at_trace_alone(self) -> None:
        """O43. Its text is open, so this only asks for lines without any request."""
        lines = {}
        for level in ("debug", "trace"):
            service = serve("--log-level", level, "--sweep-ms", "10")
            self.addCleanup(service.discard)
            log = service.program.stderr.lines
            enough = len(log) + 5
            lines[level] = poll(lambda log=log, enough=enough: len(log) >= enough, 2)
            service.stop()
        self.assertEqual(lines, {"debug": False, "trace": True})


if __name__ == "__main__":
    unittest.main()
