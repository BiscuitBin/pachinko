"""The specification's entities and their enums, every field it declares.

Each entity is a frozen dataclass with the specification's field names. A
reference to another entity is that entity's key: `Record.pocket`,
`Lease.pocket`, `SupersededRecord.pocket` and `DeadLetter.pocket` hold a pocket
key. `Lease.consumer` and `DeadLetter.nacked_by` are a consumer id, a string in
the specification too: a consumer is the id a caller sends, and no entity here.
`Queue`'s two fields, `next_position` and `last_lease_id`, are held by the
snapshot (see inspection.py).

A field the specification declares `when status = ...` is present exactly in
those states, so constructing an entity that breaks that raises `ValueError`.
That is the shape of the entity, not an invariant: the checker in
invariants.py reads only entities of the declared shape.

Timestamps and durations are whole milliseconds, an `int` (spec note N01);
payloads are `bytes` (N02); ranks are signed 64-bit integers (`-2^63` to
`2^63 - 1`, `-9223372036854775808` to `9223372036854775807`, `valid_rank`);
positions are unbounded `int` (N03).
"""

from dataclasses import dataclass, field
from enum import StrEnum

type Timestamp = int
type Duration = int

MILLISECOND: Duration = 1
SECOND: Duration = 1_000 * MILLISECOND
MINUTE: Duration = 60 * SECOND
HOUR: Duration = 60 * MINUTE

MIN_RANK: int = -(2**63)
MAX_RANK: int = 2**63 - 1


@dataclass(frozen=True)
class TraceContext:
    """Optional per-version trace context carried verbatim beside payload bytes (decision 0033)."""

    traceparent: str
    tracestate: str | None = None


def is_whole_int(value: object) -> bool:
    """Whether `value` is a whole number: an `int`, and not a `bool` or an integral float."""
    return isinstance(value, int) and not isinstance(value, bool)


def valid_rank(rank: int) -> bool:
    """`valid_rank(rank)`: whether `rank` is a signed 64-bit integer."""
    return isinstance(rank, int) and not isinstance(rank, bool) and MIN_RANK <= rank <= MAX_RANK


def rank_text(rank: int) -> str:
    """`rank` in decimal, or its sign and bit length past 2048 bits, which stays
    under Python's lowest settable int-to-str limit (640 digits). A rank that is not
    an `int`, which `valid_rank` refuses, is given by its `repr`."""
    if not isinstance(rank, int):
        return repr(rank)
    if rank.bit_length() <= 2048:
        return str(rank)
    return f"{'-' if rank < 0 else ''}<{rank.bit_length()}-bit integer>"


def value_text(value: object) -> str:
    """A config value as a refusal or a witness names it: a whole number as `rank_text`
    gives it, and any other value by its `repr`, or by its type's name when `repr`
    raises, as it does for a `Fraction` with more digits than Python's int-to-str
    limit. So naming a value never prevents the refusal."""
    try:
        return rank_text(value) if is_whole_int(value) else repr(value)
    except Exception:
        return f"<unprintable {type(value).__name__}>"


MAX_RECORD_NAME_BYTES: int = 1_024


def valid_record_name(pocket_key: str, record_key: str) -> bool:
    """`valid_record_name(pocket_key, record_key)` (decision 0030)."""
    if not isinstance(pocket_key, str) or not isinstance(record_key, str):
        return False
    if not pocket_key or not record_key:
        return False
    if len(pocket_key) + 1 + len(record_key) > MAX_RECORD_NAME_BYTES:
        return False
    if "/" in record_key:
        return False
    for segment in (*pocket_key.split("/"), record_key):
        if not segment or segment in (".", "..") or any(ch in segment for ch in ("\0", "\r", "\n")):
            return False
    try:
        pocket_bytes = pocket_key.encode("utf-8")
        record_bytes = record_key.encode("utf-8")
    except UnicodeEncodeError:
        return False
    return len(pocket_bytes) + 1 + len(record_bytes) <= MAX_RECORD_NAME_BYTES


def valid_pocket_key(pocket_key: str) -> bool:
    """`valid_pocket_key(pocket_key)`: defined by reference as `valid_record_name(pocket_key, "x")`."""
    return valid_record_name(pocket_key, "x")


class PocketStatus(StrEnum):
    QUEUED = "queued"
    LEASED = "leased"
    IDLE = "idle"
    PARKED = "parked"


class RecordStatus(StrEnum):
    QUEUED = "queued"
    HELD = "held"


class Mark(StrEnum):
    UNSETTLED = "unsettled"
    ACKED = "acked"
    NACKED = "nacked"


class ShedReason(StrEnum):
    SUPERSEDED = "superseded"
    STALE = "stale"


class LeaseStatus(StrEnum):
    ACTIVE = "active"
    RELEASED = "released"
    EXPIRED = "expired"


@dataclass(frozen=True)
class Pocket:
    """One pocket. `position` is present exactly while it is queued or leased."""

    key: str
    status: PocketStatus
    position: int | None
    consecutive_expiries: int

    def __post_init__(self) -> None:
        if self.status in (PocketStatus.QUEUED, PocketStatus.LEASED):
            if self.position is None:
                raise ValueError(f"a {self.status} pocket has a position: {self!r}")
        elif self.position is not None:
            raise ValueError(f"a {self.status} pocket has no position: {self!r}")


@dataclass(frozen=True)
class Record:
    """One record key's slot in a pocket.

    `held_rank`, `held_payload` and `mark` are present exactly while the record
    is held; `held_trace_context`, `nacked_at` and `deferred_position` may be
    present only then. `trace_context` and `held_trace_context` are required
    keyword-only fields so callers never drop context silently.
    """

    pocket: str
    key: str
    rank: int
    payload: bytes
    position: int
    status: RecordStatus
    held_rank: int | None = None
    held_payload: bytes | None = None
    mark: Mark | None = None
    nacked_at: Timestamp | None = None
    deferred_position: int | None = None
    trace_context: TraceContext | None = field(kw_only=True)
    held_trace_context: TraceContext | None = field(kw_only=True)

    def __post_init__(self) -> None:
        held_only = {
            "held_rank": self.held_rank,
            "held_payload": self.held_payload,
            "held_trace_context": self.held_trace_context,
            "mark": self.mark,
            "nacked_at": self.nacked_at,
            "deferred_position": self.deferred_position,
        }
        if self.status is RecordStatus.HELD:
            missing = [name for name in ("held_rank", "held_payload", "mark") if held_only[name] is None]
            if missing:
                raise ValueError(f"a held record has {', '.join(missing)}: {self!r}")
        else:
            present = [name for name, value in held_only.items() if value is not None]
            if present:
                raise ValueError(f"a queued record has no {', '.join(present)}: {self!r}")


@dataclass(frozen=True)
class SupersededRecord:
    pocket: str
    key: str
    rank: int
    payload: bytes
    reason: ShedReason
    shed_at: Timestamp
    expires_at: Timestamp
    trace_context: TraceContext | None = field(kw_only=True)


@dataclass(frozen=True)
class DeadLetter:
    pocket: str
    key: str
    rank: int
    payload: bytes
    nacked_by: str
    nacked_at: Timestamp
    expires_at: Timestamp
    trace_context: TraceContext | None = field(kw_only=True)


@dataclass(frozen=True)
class Lease:
    """A consumer's claim on one pocket.

    `id` is the specification's lease id, a 128-bit version 7 UUID held as an
    `int` (`Integer` in the specification, spec note N05). `ended_at` is
    present exactly once the lease has ended.
    """

    id: int
    pocket: str
    consumer: str
    status: LeaseStatus
    granted_at: Timestamp
    expires_at: Timestamp
    ended_at: Timestamp | None = None

    def __post_init__(self) -> None:
        ended = self.status is not LeaseStatus.ACTIVE
        if ended != (self.ended_at is not None):
            raise ValueError(f"a lease has ended_at exactly when it has ended: {self!r}")


class PublishOutcome(StrEnum):
    """The rule that answered a `Publish`: `created`, `new_key`, `superseded`, or `stale`."""

    CREATED = "created"
    NEW_KEY = "new_key"
    SUPERSEDED = "superseded"
    STALE = "stale"


class PocketFate(StrEnum):
    """Where a release left the pocket: `queued` or `idle`."""

    QUEUED = "queued"
    IDLE = "idle"
