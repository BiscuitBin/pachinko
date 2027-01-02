"""A small HTTP/1.1 client on a raw socket.

It sends the request target and the headers exactly as given. Ready-made clients rewrite
`/./`, `/../`, `%2F` and repeated headers, and those are what the suite must send.
"""

import contextlib
import json
import socket
from dataclasses import dataclass
from typing import Any, Self

Address = tuple[str, int]
Header = tuple[str, str]

JSON: Header = ("content-type", "application/json")
TIMEOUT_S = 15.0


class NoReply(Exception):
    """The peer closed the connection before a whole reply arrived."""


@dataclass(frozen=True)
class Reply:
    status: int
    headers: tuple[Header, ...]
    body: bytes

    def all(self, name: str) -> list[str]:
        """Every value of a header, in order. Names are compared without case."""
        return [value for key, value in self.headers if key.lower() == name]

    def json(self) -> Any:
        """The body as JSON. A repeated key is an error, not a silent overwrite."""
        return json.loads(self.body.decode("utf-8"), object_pairs_hook=_unique)


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError(f"repeated key in a reply: {pairs}")
    return result


class Connection:
    """One TCP connection, for one request after another or for broken ones."""

    def __init__(self, address: Address, timeout: float = TIMEOUT_S) -> None:
        self._socket = socket.create_connection(address, timeout=timeout)
        self._socket.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._buffer = b""

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def close(self) -> None:
        self._socket.close()

    def send(self, data: bytes) -> None:
        """Send bytes. A server may answer and close before it has read them all, so a
        broken pipe here is no failure: the reply, or its absence, tells."""
        with contextlib.suppress(BrokenPipeError, ConnectionResetError):
            self._socket.sendall(data)

    def read_reply(self, method: str = "GET") -> Reply:
        """Read one whole reply. Raise NoReply if the peer closes first."""
        head = self._until(b"\r\n\r\n")
        lines = head.decode("latin-1").split("\r\n")
        version, status, *_ = lines[0].split(" ", 2)
        if version != "HTTP/1.1":
            raise ValueError(f"not an HTTP/1.1 status line: {lines[0]!r}")
        headers = tuple(_header(line) for line in lines[1:])
        reply = Reply(int(status), headers, b"")
        if method == "HEAD" or reply.status in (204, 304):
            return reply
        return Reply(reply.status, headers, self._body(reply))

    def is_closed_by_peer(self, within: float) -> bool:
        """Whether the peer closes, without another byte, in the given time."""
        if self._buffer:
            return False
        self._socket.settimeout(within)
        try:
            self._buffer = self._socket.recv(65536)
        except TimeoutError:
            return False
        except ConnectionResetError:
            return True
        finally:
            self._socket.settimeout(TIMEOUT_S)
        return self._buffer == b""

    def _body(self, reply: Reply) -> bytes:
        if "chunked" in [value.lower() for value in reply.all("transfer-encoding")]:
            return self._chunks()
        lengths = reply.all("content-length")
        if len(lengths) != 1:
            raise ValueError(f"a reply needs one content-length, got {lengths}")
        return self._exactly(int(lengths[0]))

    def _chunks(self) -> bytes:
        body = b""
        while True:
            size = int(self._until(b"\r\n").split(b";")[0], 16)
            chunk = self._exactly(size)
            self._exactly(2)
            if size == 0:
                return body
            body += chunk

    def _until(self, mark: bytes) -> bytes:
        while mark not in self._buffer:
            self._receive()
        found, _, self._buffer = self._buffer.partition(mark)
        return found

    def _exactly(self, count: int) -> bytes:
        while len(self._buffer) < count:
            self._receive()
        found, self._buffer = self._buffer[:count], self._buffer[count:]
        return found

    def _receive(self) -> None:
        try:
            data = self._socket.recv(65536)
        except ConnectionResetError as error:
            raise NoReply("the peer reset the connection") from error
        if not data:
            raise NoReply(f"the peer closed after {self._buffer!r}")
        self._buffer += data


def _header(line: str) -> Header:
    name, _, value = line.partition(":")
    return name, value.strip(" \t")


def head(method: str, target: str, headers: list[Header]) -> bytes:
    """The request line and the headers, as the bytes that go out."""
    lines = [f"{method} {target} HTTP/1.1", "host: pachinko.test"]
    lines += [f"{name}: {value}" for name, value in headers]
    return ("\r\n".join(lines) + "\r\n\r\n").encode("latin-1")


def request_bytes(
    method: str, target: str, body: bytes | None = None, headers: list[Header] | None = None
) -> bytes:
    """A whole request. A body gets its length, and JSON as its type unless the caller
    gives a list of headers."""
    if headers is None:
        headers = [] if body is None else [JSON]
    if body is not None:
        headers = [*headers, ("content-length", str(len(body)))]
    return head(method, target, headers) + (body or b"")


def request(
    address: Address,
    method: str,
    target: str,
    body: bytes | None = None,
    headers: list[Header] | None = None,
) -> Reply:
    """Send one request on a connection of its own, and read the reply."""
    with Connection(address) as connection:
        connection.send(request_bytes(method, target, body, headers))
        return connection.read_reply(method)
