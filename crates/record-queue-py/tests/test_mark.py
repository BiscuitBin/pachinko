"""Marking held records with an ack or a nack."""

import gc
from collections.abc import Callable
from contextlib import suppress
from functools import partial
from itertools import count, takewhile
from typing import Any
from unittest.mock import Mock

import pytest
import record_queue as rq
from helpers import interrupt, nested, queue, runs_during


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


type MarkCall = Callable[[rq.HeldSet[str], rq.HeldRecord[str]], None]

each_way_to_mark = pytest.mark.parametrize(
    ("call", "mark"),
    [
        (lambda held, _: held.ack("a"), rq.Mark.ACKED),
        (lambda held, _: held.nack("a"), rq.Mark.NACKED),
        (lambda _, record: record.ack(), rq.Mark.ACKED),
        (lambda _, record: record.nack(), rq.Mark.NACKED),
    ],
    ids=["held.ack", "held.nack", "record.ack", "record.nack"],
)


def release_and_check(
    q: rq.RecordQueue[str], held: rq.HeldSet[str], record: rq.HeldRecord[str]
) -> rq.Mark:
    """Release a set of "a", check that its record shows the mark the end met, and return that."""
    ended = held.release()
    later = q.held or q.pull()
    unmarked = rq.Mark.UNSETTLED if len(later) else rq.Mark.ACKED
    met = rq.Mark.NACKED if ended.dead_letters else unmarked
    assert record.mark is met
    # No mark reached the set that holds the key now.
    assert [again.mark for again in later] == [rq.Mark.UNSETTLED] * len(later)
    assert later.release() == rq.Ended((), ()) and ("a" in q) is (met is rq.Mark.UNSETTLED)
    return met


@each_way_to_mark
@pytest.mark.parametrize("marked", [0, 1])
def test_a_mark_reaches_its_own_queue(marked: int, call: MarkCall, mark: rq.Mark) -> None:
    queues = [queue("a"), queue("a")]
    sets = [q.pull() for q in queues]
    records = [next(iter(held)) for held in sets]
    call(sets[marked], records[marked])
    met = [release_and_check(*of_one) for of_one in zip(queues, sets, records, strict=True)]
    assert met[marked] is mark and met[1 - marked] is rq.Mark.UNSETTLED


@pytest.mark.parametrize("further", [False, True])
def test_a_mark_made_before_its_record_is_built_shows_on_it(further: bool) -> None:
    marked = 0

    def marked_at(moment: int) -> bool:
        nonlocal marked
        q = queue("first", "a") if further else queue("a")
        pull = q.pull(1).pull if further else q.pull
        pulled: list[rq.HeldRecord[str]] = []
        seen: list[rq.HeldRecord[str]] = []

        def ack() -> None:
            with suppress(rq.RecordNotHeld):
                if q.held is not None:
                    q.held.ack("a")
                    seen.append(list(q.held)[-1])

        ran = runs_during(lambda: pulled.extend(pull()), ack, moment)
        [record] = pulled
        assert q.held is not None and list(q.held)[-1] is record
        assert record.mark is (rq.Mark.ACKED if seen else rq.Mark.UNSETTLED), moment
        assert all(other is record for other in seen), moment
        marked += len(seen)
        return ran

    assert list(takewhile(marked_at, count())) and marked


@each_way_to_mark
def test_a_mark_that_an_exception_interrupts_is_whole_or_absent(
    call: MarkCall, mark: rq.Mark
) -> None:
    met = set()
    for moment in count():
        q = queue("a")
        held = q.pull()
        [record] = held
        try:
            runs_during(partial(call, held, record), interrupt, moment)
            break
        except InterruptedError:
            met.add(release_and_check(q, held, record))
    assert met == {rq.Mark.UNSETTLED, mark}


@each_way_to_mark
def test_a_mark_that_ran_out_of_stack_is_whole_or_absent(call: MarkCall, mark: rq.Mark) -> None:
    interrupted = 0

    def started_at(depth: int) -> bool:
        nonlocal interrupted
        q = queue("a")
        held = q.pull()
        [record] = held
        started: list[bool] = []

        def start() -> None:
            started.append(True)
            call(held, record)

        try:
            nested(start, depth)
            assert record.mark is mark
        except RecursionError:
            interrupted += len(started)
        release_and_check(q, held, record)
        return bool(started)

    assert list(takewhile(started_at, count())) and interrupted


@each_way_to_mark
@pytest.mark.parametrize("outer", ["mark", "release"])
def test_a_mark_and_a_release_that_overlap_agree(outer: str, call: MarkCall, mark: rq.Mark) -> None:
    met = set()

    def overlaps_at(moment: int) -> bool:
        q = queue("a")
        held = q.pull()
        [record] = held
        refusals: list[tuple[object, ...]] = []

        def mark_it() -> None:
            try:
                call(held, record)
            except rq.HeldSetEnded as refusal:
                refusals.append(refusal.args)

        def release_and_pull_again() -> None:
            held.release()
            q.pull()

        def pull_again_and_mark_it() -> None:
            if q.held is None:
                q.pull()
            mark_it()

        if outer == "mark":
            ran = runs_during(mark_it, release_and_pull_again, moment)
        else:
            ran = runs_during(held.release, pull_again_and_mark_it, moment)
        met.add(release_and_check(q, held, record))
        # A mark that the end did not meet was refused.
        assert refusals == ([("a",)] if ran and record.mark is rq.Mark.UNSETTLED else []), moment
        return ran

    assert list(takewhile(overlaps_at, count()))
    assert met == {rq.Mark.UNSETTLED, mark}


@pytest.mark.parametrize("call", [rq.HeldSet.ack, rq.HeldSet.nack])
def test_a_release_that_comes_first_refuses_any_key(
    call: Callable[[rq.HeldSet[str], str], None],
) -> None:
    def too_late(key: str) -> int:
        """Return the first moment at which a release no longer makes the set refuse `key`."""
        for moment in count():
            held = queue("a").pull()
            with suppress(rq.HeldSetEnded):
                with suppress(rq.RecordNotHeld):
                    runs_during(partial(call, held, key), held.release, moment)
                return moment
        raise AssertionError

    assert too_late("\ud800") == too_late("a") > 0
