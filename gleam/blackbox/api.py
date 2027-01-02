"""The routes of `docs/reference/http-api.md` as functions, for the tests that are not
about the wire itself."""

import base64
import json
from typing import Any
from urllib.parse import quote

import wire
from wire import Address, Connection, Reply

Json = dict[str, Any]


def encoded(text: str) -> str:
    """One path segment: everything but unreserved characters is percent-encoded."""
    return quote(text, safe="")


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def dump(value: Any) -> bytes:
    return json.dumps(value).encode("utf-8")


def row(pocket: str, key: str, rank: int, payload: bytes = b"", trace: Json | None = None) -> Json:
    """One row of `POST /records`."""
    return {"pocket_key": pocket, "record_key": key} | version(rank, payload, trace)


def version(rank: int, payload: bytes = b"", trace: Json | None = None) -> Json:
    """The body of a `PUT`."""
    body: Json = {"rank": rank, "payload": b64(payload)}
    return body if trace is None else body | {"trace_context": trace}


def record_path(pocket: str, key: str) -> str:
    return "/records/" + "/".join(encoded(part) for part in [*pocket.split("/"), key])


class Api:
    """Calls to one address. With `keep_alive`, all go over one connection."""

    def __init__(self, address: Address, keep_alive: bool = False) -> None:
        self.address = address
        self._connection = Connection(address) if keep_alive else None

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()

    def call(self, method: str, target: str, body: Any = None) -> Reply:
        """Send `body` as JSON; None sends no body."""
        data = None if body is None else dump(body)
        if self._connection is None:
            return wire.request(self.address, method, target, data)
        self._connection.send(wire.request_bytes(method, target, data))
        reply = self._connection.read_reply(method)
        if "close" in reply.all("connection"):
            self._connection.close()
            self._connection = Connection(self.address)
        return reply

    def put(
        self, pocket: str, key: str, rank: int, payload: bytes = b"", trace: Json | None = None
    ) -> Reply:
        return self.call("PUT", record_path(pocket, key), version(rank, payload, trace))

    def publish(self, *rows: Json) -> Reply:
        return self.call("POST", "/records", {"records": list(rows)})

    def pull(self, consumer: str, limit: int = 100) -> Reply:
        return self.call("POST", f"/consumers/{encoded(consumer)}/pull", {"limit": limit})

    def lease(self, consumer: str) -> Reply:
        return self.call("GET", f"/consumers/{encoded(consumer)}/lease")

    def ack(self, lease: str, consumer: str, pocket: str, key: str) -> Reply:
        return self._mark("ack", lease, consumer, pocket, key)

    def nack(self, lease: str, consumer: str, pocket: str, key: str) -> Reply:
        return self._mark("nack", lease, consumer, pocket, key)

    def renew(self, lease: str, consumer: str) -> Reply:
        return self.call("POST", f"/leases/{lease}/renew", {"consumer_id": consumer})

    def release(self, lease: str, consumer: str) -> Reply:
        return self.call("POST", f"/leases/{lease}/release", {"consumer_id": consumer})

    def _mark(self, mark: str, lease: str, consumer: str, pocket: str, key: str) -> Reply:
        body = {"consumer_id": consumer, "pocket_key": pocket, "record_key": key}
        return self.call("POST", f"/leases/{lease}/{mark}", body)
