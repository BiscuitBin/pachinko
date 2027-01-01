"""Releasing a `HeldSet`, and reading what its end shed."""

import gc
import sys
import weakref
from collections.abc import Callable
from contextlib import suppress
from dataclasses import FrozenInstanceError
from functools import partial
from itertools import count, takewhile

import pytest
import record_queue as rq
from helpers import Stop, each_end, interrupt, nested, queue, runs_during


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
    q: rq.RecordQueue[str] = rq.RecordQueue()
    empty = q.pull()
    queue_ref = weakref.ref(q)
    del q
    assert queue_ref() is None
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
        q = queue_ref()
        seen.append((held.ended, len(held), q and len(q)))

    class Payload:
        __del__ = look

    q: rq.RecordQueue[object] = rq.RecordQueue()
    queue_ref = weakref.ref(q)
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


def test_only_the_result_keeps_a_shed_payload() -> None:
    payload = object()
    q: rq.RecordQueue[object] = rq.RecordQueue()
    references = sys.getrefcount(payload)
    q.publish("a", rank=1, payload=payload)
    held = q.pull()
    q.publish("a", rank=2, payload=None)
    assert held.release().superseded[0].payload is payload
    assert sys.getrefcount(payload) == references + 1


class Payload:
    """A payload that a weak reference can watch."""


def assert_agrees_with_core(q: rq.RecordQueue[str]) -> None:
    """Check that `q.held` is an open set if the core has one, and None if not."""
    try:
        q.pull(0)  # Refused only if the core has an open held set.
    except rq.AlreadyHeld:
        assert q.held is not None and len(q.held) > 0
        with pytest.raises(rq.HeldSetOpen):
            _ = q.held.ended
    else:
        assert q.held is None


@pytest.mark.parametrize("pull_again", [False, True])
def test_a_pull_returns_its_own_held_set_if_that_is_released_during_it(pull_again: bool) -> None:
    releases = 0

    def released_at(moment: int) -> bool:
        nonlocal releases
        q = queue("a")
        pulled: list[rq.HeldSet[str]] = []
        released: list[rq.HeldSet[str]] = []
        later: list[rq.HeldSet[str]] = []

        def release() -> None:
            if (held := q.held) is not None:
                held.release()
                released.append(held)
                if pull_again:
                    later.append(q.pull())

        ran = runs_during(lambda: pulled.append(q.pull()), release, moment)
        assert_agrees_with_core(q)
        if released:
            releases += 1
            assert pulled == released and len(pulled[0]) == 0, moment
            assert pulled[0].ended == rq.Ended((), ()), moment
            assert q.held is (later[0] if pull_again else None), moment
        return ran

    assert list(takewhile(released_at, count())) and releases


def test_records_read_during_a_pull_are_the_ones_that_stay() -> None:
    reads = 0
    for moment in count():
        q = queue("a")
        seen: list[rq.HeldRecord[str]] = []
        if not runs_during(q.pull, lambda q=q, seen=seen: seen.extend(q.held or ()), moment):
            break
        reads += len(seen)
        assert q.held is not None and (not seen or seen == list(q.held)), moment
    assert reads


def check_after_an_interrupted_release(
    q: rq.RecordQueue[str],
    held: rq.HeldSet[str],
    seen: list[rq.Shed[str]] | None = None,
) -> bool:
    """Check a set that sheds "a" and a nacked "b", and return whether it was still open."""
    assert_agrees_with_core(q)
    was_open = q.held is held
    assert len(held) == (2 if was_open else 0)
    marks = [("a", rq.Mark.UNSETTLED), ("b", rq.Mark.NACKED)]
    assert [(record.key, record.mark) for record in held] == (marks if was_open else [])
    superseded = rq.Shed("a", 1, "a", rq.ShedReason.SUPERSEDED, None)
    nacked = rq.Shed("b", 1, "b", rq.ShedReason.NACKED, None)
    ended = rq.Ended((nacked,), (superseded,))
    if not was_open:
        with pytest.raises(rq.HeldSetEnded):
            held.pull("1")  # type: ignore
        if seen is None:
            assert held.ended == ended
    before = list(seen) if seen is not None else []
    assert held.release() == held.ended == ended
    if seen is not None:
        assert seen == ([superseded, nacked] if was_open else before)
    assert [(record.key, record.rank) for record in q.pull()] == [("a", 2)]
    return was_open


@each_end
def test_a_release_that_an_exception_interrupts_can_be_repeated(
    end: Callable[[rq.HeldSet[str]], object],
) -> None:
    was_open = set()
    for moment in count():
        seen: list[rq.Shed[str]] = []
        q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
        for key in ("a", "b"):
            q.publish(key, rank=1, payload=key)
        held = q.pull()
        held.nack("b")
        q.publish("a", rank=2, payload="newer")
        try:
            ran = runs_during(partial(end, held), interrupt, moment)
        except RecursionError, rq.OnShedFailed:
            pass
        else:
            if not ran:
                break
            # Under a block stop, interrupting `on_shed` adds a stop note and `leave` returns.
            assert isinstance(end, partial) and end.args == (Stop,) and seen and q.held is None
        was_open.add(check_after_an_interrupted_release(q, held, seen))
    assert was_open == {True, False}


def test_a_release_that_ran_out_of_stack_can_be_repeated() -> None:
    was_open = []
    for depth in count():
        q = queue("a", "b")
        held = q.pull()
        held.nack("b")
        q.publish("a", rank=2, payload="newer")
        try:
            nested(held.release, depth)
        except RecursionError:
            was_open.append(check_after_an_interrupted_release(q, held))
            if was_open[-1]:
                break  # The stack ran out before the set ended, as it will from here on.
    assert False in was_open


def test_a_release_that_ran_out_of_stack_still_drops_the_queue_and_records() -> None:
    ended = 0
    for depth in count():
        q: rq.RecordQueue[object] = rq.RecordQueue()
        payload = Payload()
        q.publish("a", rank=1, payload=payload)
        held = q.pull()
        kept = [weakref.ref(q), weakref.ref(payload), *map(weakref.ref, held)]
        del payload
        try:
            nested(held.release, depth)
            continue
        except RecursionError:
            if q.held is held:
                break  # The stack ran out before the set ended, as it will from here on.
        del q
        assert [ref() for ref in kept] == [None] * 3, depth
        ended += 1
    assert ended


@pytest.mark.parametrize("call", [list, rq.HeldSet.pull])
def test_a_set_released_while_it_builds_records_keeps_none(
    call: Callable[[rq.HeldSet[object]], object],
) -> None:
    for moment in count():
        q: rq.RecordQueue[object] = rq.RecordQueue()
        payloads = []
        for key in ("a", "b"):
            payload = Payload()
            payloads.append(weakref.ref(payload))
            q.publish(key, rank=1, payload=payload)
        del payload
        held = q.pull(1)
        del q
        ran = True
        with suppress(rq.HeldSetEnded):
            ran = runs_during(partial(call, held), held.release, moment)
        if not ran:
            break
        assert [payload() for payload in payloads] == [None, None], moment


@pytest.mark.parametrize("pull_again", [False, True])
def test_a_release_during_a_release_of_the_same_set_gives_the_same_result(pull_again: bool) -> None:
    def released_at(moment: int) -> bool:
        q = queue("a")
        held = q.pull()
        q.publish("a", rank=2, payload="newer")
        results: list[rq.Ended[str]] = []
        later: list[rq.HeldSet[str]] = []

        def release() -> None:
            results.append(held.release())
            if pull_again:
                later.append(q.pull())

        ran = runs_during(lambda: results.append(held.release()), release, moment)
        assert_agrees_with_core(q)
        shed = rq.Shed("a", 1, "a", rq.ShedReason.SUPERSEDED, None)
        assert all(result is results[0] for result in results), moment
        assert results[0] == rq.Ended((), (shed,)), moment
        assert q.held is (later[0] if later else None), moment
        return ran

    assert list(takewhile(released_at, count()))


def test_an_ended_is_a_frozen_value() -> None:
    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    ended = rq.Ended((), (shed,))
    assert ended != rq.Ended((), ()) and ended != rq.Ended((shed,), (shed,))
    with pytest.raises(FrozenInstanceError):
        ended.superseded = ()  # type: ignore
