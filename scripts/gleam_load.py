"""Measure the Gleam service over loopback HTTP, for information only.

Start one service, publish to it, and then pull, ack and release what was published. The
client is Python and runs on the same machine, so the figures are a floor for the service
and no limit of it. They are good for comparing two commits on one machine.

What counts: a publish that stored its version, and a record that was pulled, acked, and
whose lease was then released. Any other answer fails the run, and so does a phase in
which nothing was done. A failed run prints no figures.

`just gleam-load` builds the service first and then runs this.
"""

import os
import platform
import sys
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "gleam" / "blackbox"))

from api import Api, row
from program import serve
from wire import Address, Reply

WORKERS = 8  # processes, each with one connection
WARM_UP_S = 2.0
PHASE_S = 10.0
POCKETS = 50  # for each worker
ROWS = 100  # in one batch
PAYLOAD = b"x" * 100


@dataclass(frozen=True)
class Work:
    """What one worker did in one phase."""

    count: int
    started: float  # monotonic, which all processes of one machine share
    ended: float


class Unexpected(Exception):
    """An answer that a run without faults does not get."""


def expect(reply: Reply, outcomes: set[str]) -> str:
    """The outcome of the reply, which must be one of these."""
    outcome = reply.json().get("outcome") if reply.status == 200 else None
    if outcome not in outcomes:
        raise Unexpected(reply)
    return outcome


def publish_one_by_one(api: Api, worker: str, until: float) -> Work:
    started = time.monotonic()
    count = 0
    while time.monotonic() < until:
        reply = api.put(f"{worker}/{count % POCKETS}", f"k{count}", 1, PAYLOAD)
        expect(reply, {"created", "new_key"})
        count += 1
    return Work(count, started, time.monotonic())


def publish_in_batches(api: Api, worker: str, until: float) -> Work:
    started = time.monotonic()
    count = 0
    while time.monotonic() < until:
        pocket = f"{worker}/{count // ROWS % POCKETS}"
        reply = api.publish(*(row(pocket, f"k{count + n}", 1, PAYLOAD) for n in range(ROWS)))
        outcomes = reply.json().get("outcomes") if reply.status == 200 else None
        if outcomes is None or len(outcomes) != ROWS or set(outcomes) - {"created", "new_key"}:
            raise Unexpected(reply)
        count += ROWS
    return Work(count, started, time.monotonic())


def pull_ack_release(api: Api, worker: str, until: float) -> Work:
    """Until the time is up, or nothing is left in line."""
    started = ended = time.monotonic()
    count = 0
    while time.monotonic() < until:
        reply = api.pull(worker)
        if expect(reply, {"batch", "no_pocket"}) == "no_pocket":
            break
        batch = reply.json()
        lease = batch["lease_id"]
        if not batch["records"]:
            raise Unexpected(reply)
        for record in batch["records"]:
            reply = api.ack(lease, worker, batch["pocket_key"], record["record_key"])
            if reply.status != 200 or reply.json().keys() != {"expires_at"}:
                raise Unexpected(reply)
        reply = api.release(lease, worker)
        if reply.status != 200 or reply.json()["lease_id"] != lease:
            raise Unexpected(reply)
        count += len(batch["records"])
        ended = time.monotonic()
    return Work(count, started, ended)


Phase = Callable[[Api, str, float], Work]


def work(address: Address, phase: Phase, worker: str, seconds: float) -> Work:
    api = Api(address, keep_alive=True)
    try:
        return phase(api, worker, time.monotonic() + seconds)
    finally:
        api.close()


def measure(
    pool: ProcessPoolExecutor, address: Address, name: str, phase: Phase, seconds: float
) -> float:
    """Run one phase in all workers. Returns how much was done in a second."""
    futures = [
        pool.submit(work, address, phase, f"{name}-{number}", seconds) for number in range(WORKERS)
    ]
    done = [future.result() for future in futures]
    total = sum(one.count for one in done)
    if total == 0:
        raise Unexpected(f"nothing was done in the phase {name!r}")
    return total / (max(one.ended for one in done) - min(one.started for one in done))


def main() -> int:
    started = time.monotonic()
    service = serve()
    try:
        with ProcessPoolExecutor(WORKERS) as pool:
            measure(pool, service.address, "warm-up", publish_one_by_one, WARM_UP_S)
            measure(pool, service.address, "warm-up-pull", pull_ack_release, WARM_UP_S)
            single = measure(pool, service.address, "single", publish_one_by_one, PHASE_S)
            rows = measure(pool, service.address, "batch", publish_in_batches, PHASE_S)
            acked = measure(pool, service.address, "pull", pull_ack_release, PHASE_S)
        service.stop()
    finally:
        service.discard()
    print(f"machine: {platform.platform()}, {os.cpu_count()} processors")
    print(
        f"client: Python {platform.python_version()}, {WORKERS} processes with one connection each"
    )
    print(f"records with {len(PAYLOAD)} bytes of payload")
    print(f"PUT /records/...: {single:,.0f} publishes/s")
    print(f"POST /records with {ROWS} rows: {rows:,.0f} publishes/s")
    print(f"pull, ack each record, release: {acked:,.0f} records/s")
    print(f"took {time.monotonic() - started:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
