"""Releasing a `HeldSet`, and reading what its end shed."""

import weakref
from dataclasses import FrozenInstanceError

import pytest
import record_queue as rq


def test_release_example() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    q.publish("a", rank=1, payload="a1")
    q.publish("b", rank=1, payload="b1")
    held = q.pull(limit=1)
    (rec,) = list(held)
    q.publish("a", rank=2, payload="a2")  # deferred behind held a@1

    ended = held.release()
    assert ended == rq.Ended(
        dead_letters=(),
        superseded=(rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),),
    )
    assert held.release() == ended and held.ended == ended
    assert len(held) == 0 and not held and list(held) == [] and q.held is None
    assert (rec.key, rec.rank, rec.payload, rec.mark) == ("a", 1, "a1", rq.Mark.UNSETTLED)

    again = q.pull(limit=2)
    assert [(r.key, r.rank) for r in again] == [("a", 2), ("b", 1)]  # a@2 kept old place
    with pytest.raises(rq.HeldSetOpen):
        _ = again.ended


def test_an_empty_pull_is_already_ended() -> None:
    empty = rq.RecordQueue[str]().pull()
    assert empty.ended == rq.Ended((), ())
    assert empty.release() == empty.ended == rq.Ended((), ())


def test_a_release_ends_only_the_hold_of_its_own_queue() -> None:
    first: rq.RecordQueue[str] = rq.RecordQueue()
    second: rq.RecordQueue[str] = rq.RecordQueue()
    first.publish("a", rank=1, payload="a1")
    second.publish("a", rank=1, payload="a1")
    held, other = first.pull(), second.pull()
    held.release()
    assert first.held is None and second.held is other
    with pytest.raises(rq.AlreadyHeld):
        second.pull()


def test_code_run_by_what_a_release_frees_sees_the_set_ended_and_empty() -> None:
    seen = []

    def look(_: object) -> None:
        seen.append((held.ended, len(held)))

    class Payload:
        __del__ = look

    q: rq.RecordQueue[object] = rq.RecordQueue()
    q.publish("a", rank=1, payload=None)
    q.publish("b", rank=1, payload=Payload())
    held = q.pull(1)
    record = weakref.ref(next(iter(held)), look)
    del q
    held.release()
    assert record() is None and seen == [(rq.Ended((), ()), 0)] * 2


def test_an_ended_is_a_frozen_value() -> None:
    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    ended = rq.Ended((), (shed,))
    assert ended != rq.Ended((), ()) and ended != rq.Ended((shed,), (shed,))
    with pytest.raises(FrozenInstanceError):
        ended.superseded = ()  # type: ignore
