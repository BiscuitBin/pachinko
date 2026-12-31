"""Pulling records into a `HeldSet`, and publishing while it is open."""

import gc
from typing import Any

import pytest
import record_queue as rq


def test_pull_and_defer_example() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    empty = q.pull()
    assert len(empty) == 0 and not empty and list(empty) == [] and q.held is None

    q.publish("b", rank=1, payload="b1")
    q.publish("a", rank=1, payload="a1")
    held = q.pull(limit=1)
    assert q.held is held and len(held) == 1 and bool(held)
    (rec,) = list(held)
    assert (rec.key, rec.rank, rec.payload, rec.mark) == ("b", 1, "b1", rq.Mark.UNSETTLED)

    d1 = q.publish("b", rank=2, payload="b2")
    assert d1 == rq.Published(rq.Outcome.SUPERSEDED, None)
    d2 = q.publish("b", rank=3, payload="b3")
    assert d2 == rq.Published(
        rq.Outcome.SUPERSEDED, rq.Shed("b", 2, "b2", rq.ShedReason.SUPERSEDED, None)
    )
    assert rec.rank == 1 and rec.payload == "b1"
    with pytest.raises(rq.AlreadyHeld):
        q.pull()
    with pytest.raises(rq.EqualRank):
        q.publish("b", rank=3, payload="b3")


def test_pull_more_example() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    for i, key in enumerate(["a", "b", "c"]):
        q.publish(key, rank=1, payload=f"v{i}")

    held = q.pull(limit=1)
    it = iter(held)
    more = held.pull(limit=1)
    assert [r.key for r in more] == ["b"]
    assert [r.key for r in it] == ["a"]  # loop started before pull() excludes "b"
    assert list(held)[1] is more[0]  # same HeldRecord identity
    assert held.pull(limit=0) == [] and held.pull(limit=-1) == []
    assert [r.key for r in held.pull()] == ["c"]
    assert held.pull() == []  # nothing queued returns empty list, does not raise
    held.release()
    for ended in (held, rq.RecordQueue[str]().pull()):
        with pytest.raises(rq.HeldSetEnded) as refusal:
            ended.pull()
        assert refusal.value.args == ()


def queue(*keys: str) -> rq.RecordQueue[str]:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    for key in keys:
        q.publish(key, rank=1, payload=key)
    return q


@pytest.mark.parametrize(
    ("limit", "count"),
    [(None, 3), (1, 1), (2, 2), (4, 3), (2**63 - 1, 3), (2**63, 3), (10**100, 3)],
)
def test_a_limit_takes_that_many_records(limit: int | None, count: int) -> None:
    held = queue("c", "b", "a").pull(limit)
    assert [record.key for record in held] == ["c", "b", "a"][:count]


@pytest.mark.parametrize("limit", [0, -1, -(2**63), -(10**100)])
def test_a_limit_below_one_holds_nothing(limit: int) -> None:
    q = queue("a")
    assert len(q.pull(limit)) == 0
    assert q.held is None
    assert len(q.pull()) == 1


def test_each_empty_pull_returns_its_own_held_set() -> None:
    q = queue()
    first, second = q.pull(), q.pull()
    assert first is not second
    assert q.held is None


def test_a_limit_is_compared_as_an_int_whatever_its_class_does() -> None:
    class Limit(int):
        def __lt__(self, other: int) -> bool:
            raise AssertionError

        __le__ = __gt__ = __ge__ = __lt__

    assert len(queue("a").pull(Limit(-(2**63) - 1))) == 0


@pytest.mark.parametrize("limit", [None, 1, 0, -1, 10**100])
@pytest.mark.parametrize("keys", ["a", "ab"])
def test_a_pull_is_refused_while_a_held_set_is_open(limit: int | None, keys: str) -> None:
    q = queue(*keys)
    held = q.pull(1)
    with pytest.raises(rq.AlreadyHeld):
        q.pull(limit)
    assert q.held is held
    assert [record.key for record in held] == ["a"]


class Index:
    """Converts to an int, but is not one."""

    def __index__(self) -> int:
        return 1


@pytest.mark.parametrize("limit", ["1", 1.0, Index()])
def test_a_limit_that_is_no_int_is_a_type_error(limit: Any) -> None:
    q = queue("a", "b")
    with pytest.raises(TypeError):
        q.pull(limit)
    assert q.held is None
    held = q.pull(1)
    with pytest.raises(TypeError):
        q.pull(limit)
    with pytest.raises(TypeError):
        held.pull(limit)


def test_a_further_pull_that_holds_nothing_keeps_the_set_open() -> None:
    q = queue("a", "b")
    held = q.pull(1)
    assert held.pull(-(2**63)) == []
    assert len(held.pull()) == 1
    for limit in (0, -1, -(2**63), 1, None, 10**100):
        assert held.pull(limit) == []
    assert q.held is held and len(held) == 2


@pytest.mark.parametrize("call", ["release", "pull", "ack"])
def test_a_finalizer_can_use_the_set_during_a_pull(call: str) -> None:
    class Payload:
        def __init__(self) -> None:
            self.cycle = self

        def __del__(self) -> None:
            if call == "ack":
                # The pull holds this key, but has not built its record yet.
                held.ack(keys[-2])
            else:
                getattr(held, call)()

    q: rq.RecordQueue[object] = rq.RecordQueue()
    # Enough records that the collector runs, and frees the payload, while they are pulled.
    keys = [str(key) for key in range(2 * gc.get_threshold()[0])]
    for key in keys:
        q.publish(key, rank=1, payload=None)
    held = q.pull(1)
    gc.collect()
    q.publish("0", rank=0, payload=Payload())
    assert q.held is held and len(held) == 1
    # This leaves one record for the finalizer to pull.
    records = held.pull(len(keys) - 2)
    assert q.held is (None if call == "release" else held)
    in_set = {"release": [], "pull": keys, "ack": keys[:-1]}[call]
    assert [record.key for record in held] == in_set
    marked = [record.key for record in records if record.mark is rq.Mark.ACKED]
    assert marked == ([keys[-2]] if call == "ack" else [])


def test_a_held_set_gives_the_same_read_only_records_each_time() -> None:
    q: rq.RecordQueue[object] = rq.RecordQueue()
    payload = object()
    q.publish("a", rank=1, payload=payload)
    held = q.pull()
    [record] = held
    assert record.payload is payload
    assert next(iter(held)) is record
    for name in ("key", "rank", "payload", "mark"):
        with pytest.raises(AttributeError):
            setattr(record, name, None)
