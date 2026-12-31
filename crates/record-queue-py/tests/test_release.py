"""Releasing a `HeldSet`, and reading what its end shed."""

import gc
import weakref
from collections.abc import Callable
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


def test_code_run_by_what_a_release_frees_sees_the_final_result() -> None:
    seen = []

    def look(_: object) -> None:
        q = queue()
        seen.append((held.ended, len(held), q and len(q)))

    class Payload:
        __del__ = look

    q: rq.RecordQueue[object] = rq.RecordQueue()
    queue = weakref.ref(q)
    q.publish("acked", rank=1, payload=Payload())
    q.publish("nacked", rank=1, payload=None)
    q.publish("queued", rank=1, payload=Payload())
    held = q.pull(2)
    held.ack("acked")
    held.nack("nacked", note="bad")
    record = weakref.ref(next(iter(held)), look)
    del q
    ended = held.release()
    assert ended == rq.Ended((rq.Shed("nacked", 1, None, rq.ShedReason.NACKED, "bad"),), ())
    # The record and the payload it consumed, while one key is stored, and then the payload that
    # goes with the queue.
    assert record() is None and seen == [(ended, 0, 1), (ended, 0, 1), (ended, 0, None)]


def test_a_record_kept_after_a_release_keeps_no_other_payload_or_note() -> None:
    class Object:
        pass

    payload, note = Object(), Object()
    others = weakref.ref(payload), weakref.ref(note)
    q: rq.RecordQueue[object] = rq.RecordQueue()
    q.publish("kept", rank=1, payload=None)
    q.publish("other", rank=1, payload=payload)
    held = q.pull()
    kept = next(iter(held))
    held.nack("other", note=note)
    held.release()
    del q, held, payload, note
    gc.collect()
    assert kept.key == "kept" and [other() for other in others] == [None, None]


class Garbage:
    """An object that only the collector frees, which then runs `finalizer`."""

    def __init__(self, finalizer: Callable[[], object]) -> None:
        self.finalizer = finalizer
        self.cycle = self

    def __del__(self) -> None:
        self.finalizer()


def make_due(finalizer: Callable[[], object]) -> list[tuple[list[None]]]:
    """Make the collector run `finalizer` when the first call to allocate an object returns.

    Keep the result until then. It is more objects than the collector's threshold, made while the
    collector is off. They are tuples of one, which leaves none of those for a call to reuse.
    """
    gc.collect()
    gc.disable()
    Garbage(finalizer)
    due: list[tuple[list[None]]] = [([],) for _ in range(2 * gc.get_threshold()[0])]
    gc.enable()
    return due


# The first collection runs as the queue ends the set, and the second as its result is built.
@pytest.mark.parametrize("collection", [1, 2])
def test_a_finalizer_that_runs_during_a_release_finds_the_set_ended(collection: int) -> None:
    seen: list[object] = []

    def look() -> None:
        seen.extend([q.held, len(held), q.pull(1)])
        for call in (held.pull, lambda: held.ack("0"), lambda: held.nack("0")):
            try:
                call()
            except rq.HeldSetEnded as refusal:
                seen.append(refusal.args)
        seen.extend([held.release(), held.ended])

    q: rq.RecordQueue[None] = rq.RecordQueue()
    # Enough versions to shed that the collector runs again while the result is built.
    count = 2 * gc.get_threshold()[0]
    for rank in (1, 2):
        for key in range(count):
            q.publish(str(key), rank=rank, payload=None)
        held = q.held or q.pull()
    due = make_due(look if collection == 1 else lambda: Garbage(look))
    assert not seen
    ended = held.release()
    assert due and len(ended.superseded) == count

    was_held, length, later, *refused, first, second = seen
    assert (was_held, length, refused) == (None, 0, [(), ("0",), ("0",)])
    assert first is second is ended
    # The later hold is still open.
    assert isinstance(later, rq.HeldSet)
    assert q.held is later
    assert [(record.key, record.mark) for record in later] == [("0", rq.Mark.UNSETTLED)]
    assert later.release() == rq.Ended((), ())


@pytest.mark.parametrize("call", ["ack", "nack"])
def test_a_set_that_a_finalizer_releases_during_a_mark_refuses_it(call: str) -> None:
    q: rq.RecordQueue[None] = rq.RecordQueue()
    q.publish("a", rank=1, payload=None)
    held = q.pull()
    [record] = held
    mark = getattr(held, call)
    with pytest.raises(rq.HeldSetEnded):
        # Inside the block, because entering it allocates.
        due = make_due(held.release)
        mark("a")
    # The end met no mark, and the record shows none.
    assert due and held.ended == rq.Ended((), ()) and "a" in q
    assert record.mark is rq.Mark.UNSETTLED


def test_an_ended_is_a_frozen_value() -> None:
    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    ended = rq.Ended((), (shed,))
    assert ended != rq.Ended((), ()) and ended != rq.Ended((shed,), (shed,))
    with pytest.raises(FrozenInstanceError):
        ended.superseded = ()  # type: ignore
