"""The rank that a queue remembers of each key that left it."""

from typing import Any

import pytest
import record_queue as rq


def test_rank_memory_example() -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(
        on_shed=seen.append, rank_memory=rq.RankMemory.EVERY_KEY
    )
    assert q.remembered_key_count == 0

    q.publish("a", rank=5, payload="a5")
    q.publish("b", rank=3, payload="b3")
    held = q.pull(limit=2)
    held.ack("a")
    held.nack("b", note="bad")
    held.release()
    assert len(q) == 0 and "a" not in q and "b" not in q
    assert q.remembered_key_count == 2

    stale = q.publish("a", rank=4, payload="a4")
    assert stale == rq.Published(rq.Outcome.STALE, rq.Shed("a", 4, "a4", rq.ShedReason.STALE, None))
    assert seen[-1] == stale.shed
    assert len(q) == 0 and q.remembered_key_count == 2

    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=5, payload="a5-again")
    with pytest.raises(rq.EqualRank):
        q.publish("b", rank=3, payload="b3-again")

    q.publish("c", rank=1, payload="c1")
    ret = q.publish("a", rank=8, payload="a8")
    assert ret == rq.Published(rq.Outcome.NEW_KEY, None)
    assert len(q) == 2 and "a" in q and q.remembered_key_count == 2

    again = q.pull()
    assert [(r.key, r.rank) for r in again] == [("c", 1), ("a", 8)]
    again.ack("a")
    again.release()  # c stays unsettled; a's remembered rank rises from 5 to 8
    assert len(q) == 1 and "a" not in q and q.remembered_key_count == 2
    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=8, payload="a8-again")
    assert [(r.key, r.rank) for r in q.pull()] == [("c", 1)]


@pytest.mark.parametrize(
    "choice", [{}, {"rank_memory": None}, {"rank_memory": rq.RankMemory.EVERY_KEY}]
)
def test_a_queue_remembers_every_key_unless_told_otherwise(choice: dict[str, Any]) -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue(**choice)
    q.publish("k1", rank=1, payload="v1")
    held = q.pull()
    held.ack("k1")
    held.release()
    assert q.remembered_key_count == 1


class Liar:
    """Says that it is a `RankMemory`."""

    @property
    def __class__(self) -> Any:
        return rq.RankMemory


@pytest.mark.parametrize("rank_memory", ["every_key", "", 1, object(), rq.RankMemory, Liar()])
def test_a_rank_memory_that_is_no_member_is_a_type_error(rank_memory: Any) -> None:
    with pytest.raises(TypeError, match="rank_memory must be"):
        rq.RecordQueue(rank_memory=rank_memory)


def test_rank_memory_is_keyword_only() -> None:
    with pytest.raises(TypeError):
        rq.RecordQueue(None, rq.RankMemory.EVERY_KEY)  # type: ignore
