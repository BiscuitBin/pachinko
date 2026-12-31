"""Delivering shed versions to `on_shed` on publish and release."""

import pickle
from collections.abc import Callable
from dataclasses import dataclass

import pytest
import record_queue as rq


class Stop(BaseException):
    """A non-`Exception` stop signal."""


@dataclass(frozen=True)
class FrozenStop(BaseException):
    """A stop that refuses attribute writes such as `__notes__`."""

    tag: str


def test_on_shed_failed_is_a_package_error_not_a_refusal_or_group() -> None:
    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    error = ValueError("bad payload")
    failed = rq.OnShedFailed([(shed, error)])

    assert rq.OnShedFailed.__bases__ == (rq.RecordQueueError,)
    assert isinstance(failed, rq.RecordQueueError)
    assert not isinstance(failed, rq.Refusal)
    assert not isinstance(failed, BaseExceptionGroup)
    assert not hasattr(rq, "FailedDelivery")
    assert failed.failures == ((shed, error),)
    assert isinstance(failed.failures, tuple)
    assert failed.__cause__ is None
    assert failed.__notes__ == ["'a'@1: ValueError: bad payload"]


def test_on_shed_failed_survives_pickle_round_trip() -> None:
    shed1 = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    shed2 = rq.Shed("b", 2, "b2", rq.ShedReason.STALE, None)
    failed = rq.OnShedFailed([(shed1, ValueError("one")), (shed2, RuntimeError("two"))])

    rebuilt = pickle.loads(pickle.dumps(failed))
    assert type(rebuilt) is rq.OnShedFailed
    assert str(rebuilt) == str(failed)
    assert [shed for shed, _ in rebuilt.failures] == [shed1, shed2]
    assert [(type(error), error.args) for _, error in rebuilt.failures] == [
        (ValueError, ("one",)),
        (RuntimeError, ("two",)),
    ]
    assert rebuilt.__notes__ == failed.__notes__


def test_on_shed_is_keyword_only() -> None:
    with pytest.raises(TypeError):
        rq.RecordQueue(lambda _: None)  # type: ignore
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=None)
    assert q.publish("a", rank=1, payload="a1") == rq.Published(rq.Outcome.NEW_KEY, None)


def test_non_callable_on_shed_is_a_type_error_and_falsy_callable_runs() -> None:
    for bad in (123, "not callable"):
        with pytest.raises(TypeError):
            rq.RecordQueue(on_shed=bad)  # type: ignore

    seen: list[rq.Shed[str]] = []

    class FalsyCallback:
        def __bool__(self) -> bool:
            return False

        def __call__(self, shed: rq.Shed[str]) -> None:
            seen.append(shed)

    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=FalsyCallback())
    q.publish("a", rank=1, payload="a1")
    q.publish("a", rank=2, payload="a2")
    held = q.pull()
    q.publish("a", rank=3, payload="a3")
    held.release()
    assert seen == [
        rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("a", 2, "a2", rq.ShedReason.SUPERSEDED, None),
    ]


def test_publish_delivers_only_the_three_shedding_routes_after_committing() -> None:
    seen: list[rq.Shed[str]] = []
    states: list[tuple[int, bool, rq.HeldSet[str] | None]] = []

    def record(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        states.append((len(q), shed.key in q, q.held))

    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=record)
    # New key: sheds nothing.
    assert q.publish("a", rank=1, payload="a1") == rq.Published(rq.Outcome.NEW_KEY, None)
    assert seen == []

    # Queued supersede: delivers a@1 after committing a@2.
    r_queued = q.publish("a", rank=2, payload="a2")
    queued_shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    assert r_queued == rq.Published(rq.Outcome.SUPERSEDED, queued_shed)
    assert seen == [queued_shed]
    assert states == [(1, True, None)]

    # First deferral behind held a@2: sheds nothing.
    held = q.pull()
    assert q.publish("a", rank=3, payload="a3") == rq.Published(rq.Outcome.SUPERSEDED, None)
    assert len(seen) == 1

    # Deferred supersede: delivers a@3 after replacing deferred version with a@4.
    r_deferred = q.publish("a", rank=4, payload="a4")
    deferred_shed = rq.Shed("a", 3, "a3", rq.ShedReason.SUPERSEDED, None)
    assert r_deferred == rq.Published(rq.Outcome.SUPERSEDED, deferred_shed)

    # Stale publish: delivers a@3 as stale.
    r_stale = q.publish("a", rank=3, payload="late")
    stale_shed = rq.Shed("a", 3, "late", rq.ShedReason.STALE, None)
    assert r_stale == rq.Published(rq.Outcome.STALE, stale_shed)
    assert seen == [queued_shed, deferred_shed, stale_shed]
    assert states == [(1, True, None), (1, True, held), (1, True, held)]

    # Refusals deliver nothing.
    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=4, payload="dup")
    with pytest.raises(rq.RankOutOfRange):
        q.publish("a", rank=2**63, payload="big")
    with pytest.raises(UnicodeEncodeError):
        q.publish("\ud800", rank=1, payload="bad")
    assert len(seen) == 3


def test_publish_commit_stands_when_on_shed_raises_exception() -> None:
    calls: list[rq.Shed[str]] = []
    errors = [ValueError("first"), RuntimeError("second"), KeyError("third")]

    def fail(shed: rq.Shed[str]) -> None:
        calls.append(shed)
        raise errors[len(calls) - 1]

    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=fail)
    q.publish("a", rank=1, payload="a1")

    with pytest.raises(rq.OnShedFailed) as supersede_exc:
        q.publish("a", rank=2, payload="a2")
    superseded = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    assert supersede_exc.value.failures == ((superseded, errors[0]),)
    assert supersede_exc.value.__cause__ is None
    assert supersede_exc.value.__context__ is None
    assert supersede_exc.value.__notes__ == ["'a'@1: ValueError: first"]

    # New version a@2 stayed stored; repeating it is refused and does not call on_shed.
    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=2, payload="a2")
    assert len(calls) == 1

    # Stale version is never stored; repeating it sheds and calls on_shed a second time.
    stale = rq.Shed("a", 1, "late", rq.ShedReason.STALE, None)
    for expected_error in (errors[1], errors[2]):
        with pytest.raises(rq.OnShedFailed) as stale_exc:
            q.publish("a", rank=1, payload="late")
        assert stale_exc.value.failures == ((stale, expected_error),)
        assert stale_exc.value.__cause__ is None
    assert calls == [superseded, stale, stale]


def test_publish_stop_propagates_without_a_stop_note_after_committing() -> None:
    stop = Stop("cancelled")

    def halt(_: rq.Shed[str]) -> None:
        raise stop

    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=halt)
    q.publish("a", rank=1, payload="a1")
    with pytest.raises(Stop) as exc_info:
        q.publish("a", rank=2, payload="a2")
    assert exc_info.value is stop
    assert not hasattr(exc_info.value, "__notes__")
    assert exc_info.value.__cause__ is None

    # The supersede committed before on_shed raised the stop.
    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=2, payload="a2")


def test_on_shed_example() -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
    q.publish("a", rank=1, payload="a1")
    q.publish("b", rank=1, payload="b1")
    q.publish("a", rank=2, payload="a2")  # delivers a@1 (SUPERSEDED)
    assert seen == [rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)]

    held = q.pull(limit=2)
    q.publish("a", rank=3, payload="a3")  # deferred; sheds nothing yet
    q.publish("b", rank=2, payload="b2")  # deferred; sheds nothing yet
    ended = held.release()
    assert len(seen) == 3 and tuple(seen[1:]) == ended.superseded
    held.release()  # repeat release returns cached Ended without re-invoking on_shed
    assert len(seen) == 3


def three_deferred(
    on_shed: Callable[[rq.Shed[str]], None],
) -> tuple[rq.RecordQueue[str], rq.HeldSet[str], tuple[rq.Shed[str], rq.Shed[str], rq.Shed[str]]]:
    """Return a queue, an open hold of three keys in non-key order, and what release will shed."""
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=on_shed)
    for key in ("c", "a", "b"):
        q.publish(key, rank=1, payload=f"{key}1")
    held = q.pull()
    for key in ("c", "a", "b"):
        q.publish(key, rank=2, payload=f"{key}2")
    expected = (
        rq.Shed("c", 1, "c1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("b", 1, "b1", rq.ShedReason.SUPERSEDED, None),
    )
    return q, held, expected


def test_release_commits_and_caches_ended_before_first_on_shed_call() -> None:
    seen: list[rq.Shed[str]] = []
    snapshots: list[tuple[object, ...]] = []

    def observe(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        snapshots.append((q.held, len(q), "a" in q, len(held), bool(held), list(held), held.ended))

    q, held, expected = three_deferred(observe)
    expected_ended = rq.Ended((), expected)
    assert held.release() == expected_ended
    assert seen == list(expected)
    assert snapshots == [(None, 3, True, 0, False, [], expected_ended)] * 3


def test_release_with_nothing_shed_and_empty_pull_do_not_call_on_shed() -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
    empty = q.pull()
    assert empty.release() == rq.Ended((), ())
    q.publish("a", rank=1, payload="a1")
    held = q.pull()
    assert held.release() == rq.Ended((), ())
    assert seen == []


def test_release_continues_after_exceptions_and_reports_all_failures() -> None:
    seen: list[rq.Shed[str]] = []
    err1, err3 = ValueError("one"), RuntimeError("three")

    def callback(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        if len(seen) == 1:
            raise err1
        if len(seen) == 3:
            raise err3

    q, held, expected = three_deferred(callback)
    expected_ended = rq.Ended((), expected)

    with pytest.raises(rq.OnShedFailed) as exc_info:
        held.release()
    assert seen == list(expected)
    assert exc_info.value.failures == ((expected[0], err1), (expected[2], err3))
    assert exc_info.value.__notes__ == [
        "'c'@1: ValueError: one",
        "'b'@1: RuntimeError: three",
    ]
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert q.held is None and held.ended == expected_ended

    # Repeat release returns cached Ended without calling on_shed again.
    assert held.release() == expected_ended
    assert len(seen) == 3


def test_release_stop_on_first_callback_skips_rest_without_note() -> None:
    seen: list[rq.Shed[str]] = []
    stop = Stop("abort")

    def callback(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        raise stop

    q, held, expected = three_deferred(callback)
    expected_ended = rq.Ended((), expected)

    with pytest.raises(Stop) as exc_info:
        held.release()
    assert exc_info.value is stop
    assert not hasattr(exc_info.value, "__notes__")
    assert exc_info.value.__cause__ is None
    assert seen == [expected[0]]
    assert q.held is None and held.ended == expected_ended

    # Repeat release returns cached Ended without calling on_shed again.
    assert held.release() == expected_ended
    assert len(seen) == 1


def test_release_stop_after_exception_skips_rest_with_stop_note() -> None:
    seen: list[rq.Shed[str]] = []
    stop = Stop("abort")

    def callback(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        if len(seen) == 1:
            raise ValueError("one")
        raise stop

    q, held, expected = three_deferred(callback)
    expected_ended = rq.Ended((), expected)

    with pytest.raises(Stop) as exc_info:
        held.release()
    assert exc_info.value is stop
    assert exc_info.value.__notes__ == ["on_shed failed for 1 shed version"]
    assert exc_info.value.__cause__ is None
    assert seen == [expected[0], expected[1]]
    assert q.held is None and held.ended == expected_ended

    # Repeat release returns cached Ended without calling on_shed again.
    assert held.release() == expected_ended
    assert len(seen) == 2


def test_release_stop_that_refuses_a_note_still_propagates() -> None:
    seen: list[rq.Shed[str]] = []
    stop = FrozenStop("abort")

    def callback(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        if len(seen) == 1:
            raise ValueError("one")
        raise stop

    _, held, expected = three_deferred(callback)
    with pytest.raises(FrozenStop) as exc_info:
        held.release()
    assert exc_info.value is stop
    assert seen == [expected[0], expected[1]]
    assert held.ended == rq.Ended((), expected)
