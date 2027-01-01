"""Publishing to and inspecting a `RecordQueue`."""

import gc
import sys
import weakref
from dataclasses import FrozenInstanceError
from typing import Any

import pytest
import record_queue as rq
from record_queue._native import _NativeQueue


def test_publish_and_inspect_example() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    assert len(q) == 0
    assert "k1" not in q

    r1 = q.publish("k1", rank=1, payload="v1")
    assert r1 == rq.Published(rq.Outcome.NEW_KEY, None)
    assert len(q) == 1 and "k1" in q
    assert 123 not in q and "\ud800" not in q  # type: ignore

    r2 = q.publish("k1", rank=3, payload="v3")
    assert r2 == rq.Published(
        rq.Outcome.SUPERSEDED, rq.Shed("k1", 1, "v1", rq.ShedReason.SUPERSEDED, None)
    )
    r3 = q.publish("k1", rank=2, payload="v2")
    assert r3 == rq.Published(rq.Outcome.STALE, rq.Shed("k1", 2, "v2", rq.ShedReason.STALE, None))


@pytest.mark.parametrize("rank", [2**63, -(2**63) - 1, 10**100])
def test_a_rank_outside_64_bits_is_refused(rank: int) -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    with pytest.raises(rq.RankOutOfRange):
        q.publish("k1", rank=rank, payload="v1")
    assert len(q) == 0


def test_a_broken_key_is_refused_before_its_rank() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    with pytest.raises(UnicodeEncodeError):
        q.publish("\ud800", rank=10**100, payload="v1")
    assert len(q) == 0


class Index:
    """Converts to an int, but is not one."""

    def __index__(self) -> int:
        return 1


@pytest.mark.parametrize(
    ("key", "rank"), [(123, 1), (None, 1), (b"k1", 1), ("k1", "1"), ("k1", Index())]
)
def test_a_wrong_argument_type_is_a_type_error(key: Any, rank: Any) -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    with pytest.raises(TypeError):
        q.publish(key, rank=rank, payload="v1")
    assert len(q) == 0


def test_rank_and_payload_are_keyword_only() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    with pytest.raises(TypeError):
        q.publish("k1", 1, payload="v1")  # type: ignore
    with pytest.raises(TypeError):
        q.publish("k1", "v1", rank=1)  # type: ignore


def test_answers_are_frozen() -> None:
    shed = rq.Shed("k1", 1, "v1", rq.ShedReason.STALE, None)
    with pytest.raises(FrozenInstanceError):
        shed.rank = 2  # type: ignore
    published = rq.Published(rq.Outcome.STALE, shed)
    with pytest.raises(FrozenInstanceError):
        published.shed = None  # type: ignore


def test_a_shed_carries_the_payload_object_it_was_given() -> None:
    q: rq.RecordQueue[object] = rq.RecordQueue()
    stored, late = object(), object()
    q.publish("k1", rank=2, payload=stored)
    stale = q.publish("k1", rank=1, payload=late).shed
    superseded = q.publish("k1", rank=3, payload=object()).shed
    assert stale is not None and stale.payload is late
    assert superseded is not None and superseded.payload is stored


def test_two_queues_share_no_records() -> None:
    first: rq.RecordQueue[str] = rq.RecordQueue()
    second: rq.RecordQueue[str] = rq.RecordQueue()
    first.publish("k1", rank=1, payload="v1")
    assert "k1" not in second


def test_exception_hierarchy_matches_the_spec() -> None:
    tail = (Exception, BaseException, object)
    expected: dict[type[BaseException], tuple[type, ...]] = {
        rq.RecordQueueError: (rq.RecordQueueError, *tail),
        rq.Refusal: (rq.Refusal, rq.RecordQueueError, *tail),
        rq.OnShedFailed: (rq.OnShedFailed, rq.RecordQueueError, *tail),
        **{
            cls: (cls, rq.Refusal, rq.RecordQueueError, *tail)
            for cls in (
                rq.EqualRank,
                rq.AlreadyHeld,
                rq.HeldSetEnded,
                rq.RecordNotHeld,
                rq.MarkConflict,
                rq.RankOutOfRange,
                rq.HeldSetOpen,
            )
        },
    }
    exported = {
        obj
        for name in rq.__all__
        if isinstance(obj := getattr(rq, name), type) and issubclass(obj, BaseException)
    }
    assert exported == set(expected)
    for cls, mro in expected.items():
        assert cls.__mro__ == mro
    assert not issubclass(rq.OnShedFailed, (rq.Refusal, ExceptionGroup))
    assert not issubclass(UnicodeEncodeError, rq.RecordQueueError)


@pytest.mark.parametrize("state", ["queued", "held", "deferred", "noted"])
def test_a_queue_that_its_own_payload_or_note_references_is_collected(state: str) -> None:
    class Payload:
        queue: rq.RecordQueue[Payload | None]

    payload = Payload()
    payload.queue = rq.RecordQueue()
    payload.queue.publish("k1", rank=1, payload=None if state == "noted" else payload)
    if state != "queued":
        held = payload.queue.pull()
        if state == "noted":
            held.nack("k1", note=payload)
        del held
    if state == "deferred":
        payload.queue.publish("k1", rank=2, payload=payload)
    collected = weakref.ref(payload)
    del payload
    gc.collect()
    assert collected() is None


@pytest.mark.parametrize("state", ["queued", "held", "deferred", "noted"])
def test_a_cycle_that_only_the_native_queue_can_break_is_freed(state: str) -> None:
    marker = object()
    native: _NativeQueue[object] = _NativeQueue()
    held_set: rq.HeldSet[object] = rq.HeldSet(rq.RecordQueue())
    if state in ("deferred", "noted"):
        native.publish("k1", 0, None)
        native.pull(None, held_set, [])
    # A tuple cannot drop what it holds, so the queue has to. A weak reference would not show
    # that, because it dies before the cycle is broken.
    cycle: Any = (native, marker)
    if state == "noted":
        native.nack("k1", cycle, held_set, {})
    else:
        native.publish("k1", 1, cycle)
    if state == "held":
        # The queue has to drop its held set too, so the same tuple stands for one.
        native.pull(None, cycle, [])
    held = sys.getrefcount(marker)
    del native, cycle
    gc.collect()
    assert sys.getrefcount(marker) == held - 1
