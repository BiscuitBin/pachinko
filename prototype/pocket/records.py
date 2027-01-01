"""PROTOTYPE, throwaway. A small record queue that takes its arrival numbers from the caller.

The rules are those of `crates/record-queue/specs/record-queue.allium`. The Python package
`record_queue` counts arrivals itself, so it cannot show one counter for pockets and records.

Different from the crate: `pull` also adds to an open hold, and there is no held-set handle.
"""

from dataclasses import dataclass


class Refused(Exception):
    """The call changed nothing. `args[0]` is the reason, in the specification's words."""


@dataclass(frozen=True)
class Shed:
    """A version that left without being acked."""

    key: str
    rank: int
    payload: object
    reason: str  # superseded, stale or nacked
    note: object = None


@dataclass(frozen=True)
class Published:
    outcome: str  # new_key, superseded or stale
    shed: Shed | None = None

    @property
    def used_arrival(self) -> bool:
        """Whether the record queue kept the arrival number that it was offered."""
        return self.outcome == "new_key" or (self.outcome == "superseded" and self.shed is None)


@dataclass
class Held:
    """The version that was handed out."""

    rank: int
    payload: object
    mark: str = "unsettled"  # then acked or nacked
    note: object = None
    deferred_position: int | None = None  # where the first newer version arrived


@dataclass
class Record:
    """A key's newest version."""

    rank: int
    payload: object
    position: int
    held: Held | None = None


class RecordQueue:
    """One pocket's records. It owns a rank memory, or is `lent` one for a call: see `ranks.py`."""

    def __init__(self, memory) -> None:
        self.records: dict[str, Record] = {}
        self.memory = memory

    def publish(self, key: str, rank: int, arrival: int, payload: object, lent=None) -> Published:
        memory = lent or self.memory
        record = self.records.get(key)
        newest = record.rank if record else memory.last_rank(key)
        if newest is not None and rank == newest:
            raise Refused("equal_rank")
        if newest is not None and rank < newest:
            return Published("stale", Shed(key, rank, payload, "stale"))
        if record is None:
            self.records[key] = Record(rank, payload, arrival)
            return Published("new_key")
        shed = None
        if record.held and record.held.deferred_position is None:
            record.held.deferred_position = arrival  # the held version stays in its consumer's hands
        else:
            shed = Shed(key, record.rank, record.payload, "superseded")
        record.rank, record.payload = rank, payload
        return Published("superseded", shed)

    def pull(self, limit: int) -> list[tuple[str, int, object]]:
        """Hold the oldest queued records. Returns key, rank and payload of each."""
        queued = sorted((r.position, key) for key, r in self.records.items() if not r.held)
        batch = []
        for _, key in queued[: max(limit, 0)]:
            record = self.records[key]
            record.held = Held(record.rank, record.payload)
            batch.append((key, record.rank, record.payload))
        return batch

    def mark(self, key: str, mark: str, note: object = None) -> None:
        """Ack or nack. The record stays held, and the first mark stands."""
        record = self.records.get(key)
        if record is None or record.held is None:
            raise Refused("record_not_held")
        if record.held.mark not in ("unsettled", mark):
            raise Refused("mark_conflict")
        if record.held.mark == "unsettled":
            record.held.mark, record.held.note = mark, note

    def held(self) -> dict[str, Held]:
        """The held versions, oldest first."""
        found = [(r.position, key, r.held) for key, r in self.records.items() if r.held]
        return {key: held for _, key, held in sorted(found, key=lambda entry: entry[0])}

    def end(self, lent=None) -> list[Shed]:
        """End the hold. Like the crate, it does not report the versions that were acked."""
        memory = lent or self.memory
        shed = []
        for key, held in self.held().items():
            record = self.records[key]
            record.held = None
            if held.mark == "unsettled":
                if held.deferred_position is not None:
                    shed.append(Shed(key, held.rank, held.payload, "superseded"))
                continue
            if held.mark == "nacked":
                shed.append(Shed(key, held.rank, held.payload, "nacked", held.note))
            if held.deferred_position is None:
                del self.records[key]
                memory.remember(key, held.rank)
            else:
                record.position = held.deferred_position
        return shed
