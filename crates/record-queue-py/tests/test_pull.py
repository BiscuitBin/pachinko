"""Pulling records into a `HeldSet`, and publishing while it is open."""

import copy
import pickle
from collections.abc import Callable, Iterator
from contextlib import suppress
from functools import partial
from itertools import count
from typing import Any

import pytest
import record_queue as rq
from helpers import nested, queue, runs_during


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


def test_a_further_pull_takes_from_its_own_queue() -> None:
    first, second = queue("a", "b"), queue("x", "y")
    held, other = first.pull(1), second.pull(1)
    assert [record.key for record in held.pull()] == ["b"]
    assert [record.key for record in other] == ["x"]
    assert [record.key for record in other.pull()] == ["y"]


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


def a_record_of_an_ended_set() -> rq.HeldRecord[str]:
    held = queue("a").pull()
    [record] = held
    held.release()
    return record


@pytest.mark.parametrize("duplicate", [copy.copy, copy.deepcopy, pickle.dumps])
@pytest.mark.parametrize(
    "original", [queue("a"), queue("a").pull(), *queue("a").pull(), a_record_of_an_ended_set()]
)
def test_a_queue_held_set_or_record_cannot_be_duplicated(
    original: object, duplicate: Callable[[object], object]
) -> None:
    with pytest.raises(TypeError, match=f"{type(original).__name__} cannot be copied or pickled"):
        duplicate(original)


def queues_with_an_interrupted_pull() -> Iterator[rq.RecordQueue[str]]:
    """Yield each queue whose pull opened a held set, then ran out of stack before returning it."""
    for depth in count():
        q = queue("a", "b")
        try:
            nested(q.pull, depth)
        except RecursionError:
            try:
                q.pull()
            except rq.AlreadyHeld:
                yield q
            else:
                return  # The stack ran out before the held set opened, as it will from here on.


def test_held_recovers_a_held_set_that_its_pull_did_not_return() -> None:
    interrupted = list(queues_with_an_interrupted_pull())
    assert interrupted
    for q in interrupted:
        # The rebuild comes after this, and still shows the version handed out.
        q.publish("a", rank=2, payload="newer")
        held = q.held
        assert held is not None
        assert [(record.key, record.rank, record.payload) for record in held] == [
            ("a", 1, "a"),
            ("b", 1, "b"),
        ]
        with pytest.raises(rq.AlreadyHeld):
            q.pull()
        assert q.held is held


def test_an_empty_pull_does_not_return_a_held_set_opened_during_it() -> None:
    answers: list[rq.HeldSet[str]] = []

    def pull_nothing() -> None:
        # Refused if the other pull came first.
        with suppress(rq.AlreadyHeld):
            answers.append(q.pull(0))

    for moment in count():
        q = queue("a")
        opened: list[rq.HeldSet[str]] = []
        if not runs_during(
            pull_nothing, lambda q=q, opened=opened: opened.append(q.pull()), moment
        ):
            break
        assert q.held is opened[0]
        assert all(len(held) == 0 for held in answers), moment
    assert len(answers) > 1


def test_held_read_during_a_pull_is_the_set_that_stays() -> None:
    reads: list[rq.HeldSet[str] | None] = []
    for moment in count():
        q = queue("a")
        if not runs_during(q.pull, lambda q=q: reads.append(q.held), moment):
            break
        assert reads[-1] in (None, q.held), moment
    assert any(reads)


def test_a_loop_excludes_records_pulled_while_it_builds_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    held = queue("a", "b").pull(1)
    build = rq.HeldRecord.__init__
    pulled: list[rq.HeldRecord[str]] = []

    def pull_then_build(record: rq.HeldRecord[str], *row: Any) -> None:
        monkeypatch.undo()
        pulled.extend(held.pull())
        build(record, *row)

    monkeypatch.setattr(rq.HeldRecord, "__init__", pull_then_build)
    assert [record.key for record in held] == ["a"]
    assert [record.key for record in pulled] == ["b"]
    assert [record.key for record in held] == ["a", "b"]


def test_a_further_pull_that_a_release_overtakes_returns_the_records_it_took(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    q = queue("a", "b")
    held = q.pull(1)
    build = rq.HeldRecord.__init__

    def release_then_build(record: rq.HeldRecord[str], *row: Any) -> None:
        monkeypatch.undo()
        held.release()
        build(record, *row)

    monkeypatch.setattr(rq.HeldRecord, "__init__", release_then_build)
    [record] = held.pull()
    assert (record.key, record.payload, record.mark) == ("b", "b", rq.Mark.UNSETTLED)
    for call in (record.ack, record.nack):
        with pytest.raises(rq.HeldSetEnded):
            call()
    assert list(held) == [] and held.ended == rq.Ended((), ())
    assert [(again.key, again.mark) for again in q.pull()] == [
        ("a", rq.Mark.UNSETTLED),
        ("b", rq.Mark.UNSETTLED),
    ]


def test_a_further_pull_that_ran_out_of_stack_loses_no_record() -> None:
    keys = ["a", "b", "c", "d"]
    interrupted = 0
    for depth in count():
        q = queue(*keys)
        held = q.pull(1)
        [first] = held
        try:
            nested(partial(held.pull, 2), depth)
        except RecursionError:
            assert q.held is held
            shown = list(held)
            assert len(held) == len(shown) and shown[0] is first
            assert shown + held.pull() == list(held)
            assert [record.key for record in held] == keys
            if len(shown) == 1:
                break  # The stack ran out before the core held more, as it will from here on.
            assert len(shown) == 3
            interrupted += 1
    assert interrupted


def test_a_pull_during_a_pull_of_the_same_set_returns_only_its_own_records() -> None:
    first_to_hold = set()
    for moment in count():
        held = queue("a", "b", "c").pull(1)
        answers: list[list[rq.HeldRecord[str]]] = []
        seen: list[rq.HeldRecord[str]] = []

        def pull(held=held, answers=answers) -> None:
            answers.append(held.pull(1))

        def pull_and_look(held=held, pull=pull, seen=seen) -> None:
            pull()
            seen.extend(held)

        if not runs_during(pull, pull_and_look, moment):
            break
        records = list(held)
        assert [record.key for record in records] == ["a", "b", "c"]
        # Records compare by identity, so both pulls and both loops must give the same objects.
        assert sorted(answers, key=lambda answer: answer[0].key) == [[records[1]], [records[2]]]
        assert seen == records[: len(seen)], moment
        first_to_hold.add(answers[0][0].key)
    assert first_to_hold == {"b", "c"}


@pytest.mark.parametrize("pull_again", [False, True])
def test_a_release_during_a_further_pull_leaves_the_set_ended(pull_again: bool) -> None:
    answers: list[list[rq.HeldRecord[str]]] = []
    refusals = 0
    for moment in count():
        q = queue("a", "b")
        held = q.pull(1)
        later: list[rq.HeldSet[str]] = []

        def release(q=q, held=held, later=later) -> None:
            held.release()
            if pull_again:
                later.append(q.pull(1))

        try:
            if not runs_during(lambda held=held: answers.append(held.pull()), release, moment):
                break
        except rq.HeldSetEnded:
            refusals += 1
        assert len(held) == 0 and list(held) == [] and held.ended == rq.Ended((), ())
        assert q.held is (later[0] if pull_again else None), moment
        for other in later:
            # The interrupted pull took nothing from the queue for the later set.
            assert [record.key for record in [*other, *other.pull()]] == ["a", "b"], moment
    # A pull that held records before the release still returns them.
    assert refusals and answers
    assert all([record.key for record in answer] == ["b"] for answer in answers)
