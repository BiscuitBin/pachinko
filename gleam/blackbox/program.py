"""Start the program under test, watch it and stop it.

Every program gets port 0 and is stopped by the process id that was saved when it
started, never by port or by name.
"""

import contextlib
import os
import re
import shlex
import signal
import socket
import subprocess
import threading
import time
from collections.abc import Callable
from typing import IO

import wire
from wire import Address

# The two commands, each in one place. A command must replace itself with the program
# (`exec`), because signals go to the process that this module starts.
PROGRAM = "PACHINKO"  # `pachinko`, without `serve`
LAUNCHER = "PACHINKO_LAUNCHER"  # the test launcher; see launcher.py

START_S = 20.0
STOP_S = 20.0
ANY_PORT = ("--listen", "127.0.0.1:0")

# A job that a shell runs in the background starts with SIGINT ignored. Every program
# started here would inherit that, and a shell cannot trap a signal it inherits ignored.
signal.signal(signal.SIGINT, signal.default_int_handler)


def command(variable: str) -> list[str]:
    """The words of a start command. A missing one fails the tests that need it: a test
    that is skipped silently would pass for one that ran."""
    words = shlex.split(os.environ.get(variable, ""))
    if not words:
        raise RuntimeError(f"set {variable} to the start command")
    return words


class Output:
    """The lines of one stream. A thread reads them, so a full pipe never stops the
    program, and a reader never waits for ever."""

    def __init__(self, stream: IO[str]) -> None:
        self.lines: list[str] = []
        self._ended = False
        self._changed = threading.Condition()
        threading.Thread(target=self._pump, args=(stream,), daemon=True).start()

    def _pump(self, stream: IO[str]) -> None:
        with stream:
            for line in stream:
                with self._changed:
                    self.lines.append(line.rstrip("\n"))
                    self._changed.notify_all()
        with self._changed:
            self._ended = True
            self._changed.notify_all()

    def find(self, wanted: Callable[[str], bool], timeout: float, start: int = 0) -> str | None:
        """The first wanted line from `start` on. None if the stream ends, or the time is
        up, without one."""

        def found() -> str | None:
            return next((line for line in self.lines[start:] if wanted(line)), None)

        with self._changed:
            self._changed.wait_for(lambda: self._ended or found() is not None, timeout)
            return found()

    def text(self) -> str:
        """All of it, once the program has ended."""
        with self._changed:
            self._changed.wait_for(lambda: self._ended, STOP_S)
            return "\n".join(self.lines)


class Program:
    """One process of the program under test."""

    def __init__(self, words: list[str], controlled: bool = False) -> None:
        self._process = subprocess.Popen(
            words,
            stdin=subprocess.PIPE if controlled else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
        )
        assert self._process.stdout is not None and self._process.stderr is not None
        self.stdout = Output(self._process.stdout)
        self.stderr = Output(self._process.stderr)

    def address(self) -> Address | None:
        """Where it listens, or None if it ended without listening."""
        line = self.stdout.find(lambda line: line.startswith("listening on "), START_S)
        if line is not None:
            return parse_address(line.removeprefix("listening on "))
        if self._process.poll() is None and not self._exits_within(1.0):
            self.kill()
            raise AssertionError(f"neither listening nor ended after {START_S} s\n{self.log()}")
        return None

    def write(self, line: str) -> None:
        """Send one line to standard input."""
        assert self._process.stdin is not None
        self._process.stdin.write(line + "\n")
        self._process.stdin.flush()

    def send(self, number: signal.Signals) -> None:
        self._process.send_signal(number)

    def is_running(self) -> bool:
        return self._process.poll() is None

    def wait(self, timeout: float = STOP_S) -> int:
        """The exit status. A program that does not end in time is killed."""
        if not self._exits_within(timeout):
            self.kill()
            raise AssertionError(f"still running after {timeout} s\n{self.log()}")
        self._close_stdin()
        return self._process.returncode

    def kill(self) -> None:
        self._process.kill()
        self._process.wait()
        self._close_stdin()

    def log(self) -> str:
        """The last lines of standard error, for the message of a failure."""
        return "--- standard error of the program\n" + "\n".join(self.stderr.lines[-40:])

    def _close_stdin(self) -> None:
        if self._process.stdin is not None:
            with contextlib.suppress(BrokenPipeError):
                self._process.stdin.close()

    def _exits_within(self, timeout: float) -> bool:
        try:
            self._process.wait(timeout)
        except subprocess.TimeoutExpired:
            return False
        return True


class Service:
    """A program that listens, and was ready when this object was made."""

    def __init__(self, program: Program) -> None:
        self.program = program
        address = program.address()
        if address is None:
            raise AssertionError(f"ended with {program.wait()} at start\n{program.log()}")
        self.address = address
        try:
            self.wait_until_ready()
        except BaseException:
            program.kill()
            raise

    def wait_until_ready(self) -> None:
        """Wait for `/readyz` to answer 204. `listening on` comes first (O42)."""
        poll(lambda: self._readiness() == 204 or not self.program.is_running(), START_S)
        if self._readiness() != 204:
            raise AssertionError(f"did not get ready\n{self.program.log()}")

    def _readiness(self) -> int | None:
        try:
            return wire.request(self.address, "GET", "/readyz").status
        except OSError, wire.NoReply:
            return None

    def stop(self) -> None:
        """A clean stop: SIGTERM, exit 0, and nobody listens any more."""
        if not self.program.is_running():
            return
        self.program.send(signal.SIGTERM)
        status = self.program.wait()
        if status != 0:
            raise AssertionError(f"SIGTERM ended it with {status}\n{self.program.log()}")
        if accepts(self.address):
            raise AssertionError(
                f"{self.address} still accepts connections after the program ended: "
                "the start command must replace itself with the program"
            )

    def discard(self) -> None:
        """Stop it whatever its state, for the cleanup after a test that ends it itself."""
        if self.program.is_running():
            self.program.kill()


def serve(*flags: str) -> Service:
    """Start `pachinko serve` on a free port and wait until it is ready."""
    return Service(Program([*command(PROGRAM), "serve", *ANY_PORT, *flags]))


def parse_address(text: str) -> Address:
    match = re.fullmatch(r"(?:\[([0-9a-f:]+)\]|([0-9.]+)):([0-9]+)", text)
    if match is None:
        raise AssertionError(f"not an address: {text!r}")
    return match[1] or match[2], int(match[3])


def accepts(address: Address) -> bool:
    """Whether a new connection is accepted."""
    try:
        socket.create_connection(address, timeout=2).close()
    except OSError:
        return False
    return True


def poll(condition: Callable[[], bool], timeout: float, pause: float = 0.02) -> bool:
    """Ask again until it holds, or the time is up."""
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(pause)
    return True
