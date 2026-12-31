"""Marking held records with an ack or a nack."""

import gc
from collections.abc import Callable
from typing import Any
from unittest.mock import Mock

import pytest
import record_queue as rq


def test_ack_and_nack_example() -> None:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    q.publish("a", rank=1, payload="a1")
    q.publish("b", rank=1, payload="b1")
    q.publish("c", rank=1, payload="c1")

    held = q.pull(limit=2)
    rec_a, rec_b = list(held)
    q.publish("a", rank=2, payload="a2")  # deferred at arrival 3
    rec_a.ack()
    rec_b.nack(note="bad")
    held.nack("b", note="ignored")  # first note stands
    assert rec_a.mark is rq.Mark.ACKED and rec_b.mark is rq.Mark.NACKED

    ended = held.release()
    assert ended == rq.Ended(
        dead_letters=(rq.Shed("b", 1, "b1", rq.ShedReason.NACKED, "bad"),),
        superseded=(),
    )
    assert rec_b.mark is rq.Mark.NACKED  # retained after release
    # Next pull yields c@1 (arrival 2) before deferred a@2 (arrival 3)
    assert [(r.key, r.rank) for r in q.pull()] == [("c", 1), ("a", 2)]


def holding() -> tuple[rq.RecordQueue[str], rq.HeldSet[str]]:
    """Return a queue whose "queued" is not held, and its held set."""
    q: rq.RecordQueue[str] = rq.RecordQueue()
    for key in ("acked", "nacked", "unsettled", "queued"):
        q.publish(key, rank=1, payload=key)
    held = q.pull(3)
    held.ack("acked")
    held.nack("nacked")
    return q, held


@pytest.mark.parametrize("call", [rq.HeldSet.ack, rq.HeldSet.nack])
def test_a_mark_is_refused_for_the_first_reason_that_applies(
    call: Callable[[rq.HeldSet[str], Any], None],
) -> None:
    _, held = holding()
    records = list(held)
    marks = [rq.Mark.ACKED, rq.Mark.NACKED, rq.Mark.UNSETTLED]
    not_str = [1, None, b"acked", Mock(spec=str)]
    not_held = ["queued", "never published", "\ud800", ""]
    for key in not_str:
        with pytest.raises(TypeError):
            call(held, key)
    for key in not_held:
        with pytest.raises(rq.RecordNotHeld) as refusal:
            call(held, key)
        assert refusal.value.args == (key,)
    assert [record.mark for record in records] == marks

    held.release()
    for closed in (held, rq.RecordQueue[str]().pull()):
        for key in not_str:
            with pytest.raises(TypeError):
                call(closed, key)
        for key in [*not_held, "acked", "nacked", "unsettled"]:
            with pytest.raises(rq.HeldSetEnded) as ended_refusal:
                call(closed, key)
            assert ended_refusal.value.args == (key,)
    assert [record.mark for record in records] == marks


def test_the_other_mark_is_refused_and_changes_nothing() -> None:
    _, held = holding()
    acked, nacked, _ = held
    calls: list[tuple[Callable[[], None], str]] = [
        (lambda: held.nack("acked", note="late"), "acked"),
        (lambda: acked.nack(note="late"), "acked"),
        (lambda: held.ack("nacked"), "nacked"),
        (nacked.ack, "nacked"),
    ]
    for call, key in calls:
        with pytest.raises(rq.MarkConflict) as refusal:
            call()
        assert refusal.value.args == (key,)
        assert (acked.mark, nacked.mark) == (rq.Mark.ACKED, rq.Mark.NACKED)
    dead_letter = rq.Shed("nacked", 1, "nacked", rq.ShedReason.NACKED, None)
    assert held.release() == rq.Ended((dead_letter,), ())


def test_a_dead_letter_carries_the_first_note_even_if_it_is_none_or_falsy() -> None:
    _, held = holding()
    held.nack("nacked", note="late")
    note: list[object] = []
    held.nack("unsettled", note=note)
    held.nack("unsettled", note="late")
    none, falsy = held.release().dead_letters
    assert none.note is None and falsy.note is note


def test_a_mark_shows_on_the_one_record_that_every_pull_and_loop_gives() -> None:
    q, held = holding()
    unsettled = list(held)[-1]
    held.nack("unsettled")
    assert unsettled.mark is rq.Mark.NACKED
    [record] = held.pull()
    held.ack("queued")
    assert record.mark is rq.Mark.ACKED and list(held)[-1] is record
    held.release()
    # The key is held again, by another set, and its new record has no mark.
    q.publish("queued", rank=1, payload="again")
    [again] = q.pull()
    assert (again.key, again.mark) == ("queued", rq.Mark.UNSETTLED)
    for call in (record.ack, record.nack):
        with pytest.raises(rq.HeldSetEnded) as refusal:
            call()
        assert refusal.value.args == ("queued",)
    assert again.mark is rq.Mark.UNSETTLED


def test_a_record_of_an_open_set_keeps_its_queue() -> None:
    record = list(holding()[1])[-1]
    gc.collect()
    record.ack()
    assert record.mark is rq.Mark.ACKED


def test_a_key_is_compared_as_a_str_whatever_its_class_does() -> None:
    class Key(str):
        def __hash__(self) -> int:
            raise AssertionError

        def __eq__(self, other: object) -> bool:
            raise AssertionError

        def __str__(self) -> str:
            raise AssertionError

    _, held = holding()
    held.ack(Key("unsettled"))
    assert list(held)[-1].mark is rq.Mark.ACKED


def test_a_note_is_keyword_only() -> None:
    _, held = holding()
    with pytest.raises(TypeError):
        held.nack("unsettled", "note")  # type: ignore
    with pytest.raises(TypeError):
        next(iter(held)).nack("note")  # type: ignore
