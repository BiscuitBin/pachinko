"""Releasing a `HeldSet`, and reading what its end shed."""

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


@pytest.mark.parametrize("limit", [0, None])
def test_an_ended_held_set_keeps_its_result_and_leaves_a_later_one_open(limit: int | None) -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    q.publish("a", rank=1, payload="a1")
    ended = q.pull(limit)
    result = rq.Ended((), ())
    if limit is None:
        q.publish("a", rank=2, payload="a2")
        result = rq.Ended((), (rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),))
    assert ended.release() == ended.ended == result

    later = q.pull()
    q.publish("a", rank=3, payload="a3")
    records = list(later)
    assert ended.release() == ended.ended == result
    assert q.held is later and list(later) == records
    assert len(later.release().superseded) == 1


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


def test_an_ended_is_a_frozen_value() -> None:
    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    ended = rq.Ended((), (shed,))
    assert ended == rq.Ended((), (shed,))
    assert ended != rq.Ended((), ()) and ended != rq.Ended((shed,), (shed,))
    with pytest.raises(FrozenInstanceError):
        ended.superseded = ()  # type: ignore
