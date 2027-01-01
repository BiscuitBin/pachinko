"""Delivering shed versions to `on_shed` on publish and release."""

import pickle
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from itertools import count

import pytest
import record_queue as rq
from helpers import runs_during


class Stop(BaseException):
    """A non-`Exception` stop signal."""


@dataclass(frozen=True)
class FrozenStop(BaseException):
    """A stop that refuses attribute writes such as `__notes__`."""


def scripted(
    seen: list[rq.Shed[str]], errors: Sequence[BaseException | None]
) -> Callable[[rq.Shed[str]], None]:
    """Return an `on_shed` that adds each version to `seen` and raises the error in its place."""

    def on_shed(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        error = errors[len(seen) - 1]
        if error is not None:
            raise error

    return on_shed


def test_on_shed_failed_is_a_package_error_not_a_refusal_or_group() -> None:
    assert rq.OnShedFailed.__bases__ == (rq.RecordQueueError,)
    assert not hasattr(rq, "FailedDelivery")


def test_on_shed_failed_survives_pickle_round_trip() -> None:
    shed1 = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    shed2 = rq.Shed("b", 2, "b2", rq.ShedReason.STALE, None)
    failed = rq.OnShedFailed([(shed1, ValueError("one")), (shed2, RuntimeError("two"))])
    failed.add_note("added by the caller")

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


def test_non_callable_on_shed_is_a_type_error() -> None:
    with pytest.raises(TypeError):
        rq.RecordQueue(on_shed="not callable")  # type: ignore


def test_a_falsy_on_shed_is_called() -> None:
    class Collector(list[rq.Shed[str]]):
        __call__ = list.append

    seen = Collector()
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen)
    q.publish("a", rank=1, payload="a1")
    held = q.pull()
    q.publish("a", rank=2, payload="a2")
    held.release()
    assert seen == [rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)]
    seen.clear()
    q.publish("a", rank=3, payload="a3")
    assert seen == [rq.Shed("a", 2, "a2", rq.ShedReason.SUPERSEDED, None)]


def test_publish_delivers_on_the_three_shedding_routes_only() -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
    q.publish("a", rank=1, payload="a1")
    assert seen == []
    q.publish("a", rank=2, payload="a2")
    queued = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    assert seen == [queued]

    q.pull()
    q.publish("a", rank=3, payload="a3")  # deferred; sheds nothing
    assert seen == [queued]
    q.publish("a", rank=4, payload="a4")
    deferred = rq.Shed("a", 3, "a3", rq.ShedReason.SUPERSEDED, None)
    assert seen == [queued, deferred]
    q.publish("a", rank=3, payload="late")
    stale = rq.Shed("a", 3, "late", rq.ShedReason.STALE, None)
    assert seen == [queued, deferred, stale]

    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=4, payload="dup")
    with pytest.raises(rq.RankOutOfRange):
        q.publish("a", rank=2**63, payload="big")
    with pytest.raises(UnicodeEncodeError):
        q.publish("\ud800", rank=1, payload="bad")
    assert seen == [queued, deferred, stale]


def test_publish_commit_stands_when_on_shed_raises_exception() -> None:
    calls: list[rq.Shed[str]] = []
    errors = [ValueError("first"), RuntimeError("second"), KeyError("third")]
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=scripted(calls, errors))
    q.publish("a", rank=1, payload="a1")

    with pytest.raises(rq.OnShedFailed) as supersede_exc:
        q.publish("a", rank=2, payload="a2")
    superseded = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    assert supersede_exc.value.failures == ((superseded, errors[0]),)

    # New version a@2 stayed stored; repeating it is refused and does not call on_shed.
    with pytest.raises(rq.EqualRank):
        q.publish("a", rank=2, payload="a2")

    # Stale version is never stored; repeating it sheds and calls on_shed a second time.
    stale = rq.Shed("a", 1, "late", rq.ShedReason.STALE, None)
    for expected_error in (errors[1], errors[2]):
        with pytest.raises(rq.OnShedFailed) as stale_exc:
            q.publish("a", rank=1, payload="late")
        assert stale_exc.value.failures == ((stale, expected_error),)
    assert calls == [superseded, stale, stale]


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
) -> tuple[rq.RecordQueue[str], rq.HeldSet[str], rq.Ended[str]]:
    """Return a queue, an open hold of three keys in non-key order, and what release will shed."""
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=on_shed)
    for key in ("c", "a", "b"):
        q.publish(key, rank=1, payload=f"{key}1")
    held = q.pull()
    for key in ("c", "a", "b"):
        q.publish(key, rank=2, payload=f"{key}2")
    shed = (
        rq.Shed("c", 1, "c1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("b", 1, "b1", rq.ShedReason.SUPERSEDED, None),
    )
    return q, held, rq.Ended((), shed)


def test_release_commits_and_caches_ended_before_first_on_shed_call() -> None:
    seen: list[tuple[object, ...]] = []

    def observe(shed: rq.Shed[str]) -> None:
        seen.append((shed, q.held, list(held), held.ended))

    q, held, ended = three_deferred(observe)
    assert held.release() == ended
    assert seen == [(shed, None, [], ended) for shed in ended.superseded]


def test_release_continues_after_exceptions_and_reports_all_failures() -> None:
    seen: list[rq.Shed[str]] = []
    err1, err3 = ValueError("one"), RuntimeError("three")
    q, held, ended = three_deferred(scripted(seen, [err1, None, err3]))

    with pytest.raises(rq.OnShedFailed) as exc_info:
        held.release()
    assert tuple(seen) == ended.superseded
    assert exc_info.value.failures == ((seen[0], err1), (seen[2], err3))
    assert exc_info.value.__notes__ == [
        "'c'@1: ValueError: one",
        "'b'@1: RuntimeError: three",
    ]
    assert exc_info.value.__cause__ is None
    assert exc_info.value.__context__ is None
    assert q.held is None and held.ended == ended

    assert held.release() == ended
    assert len(seen) == 3


@pytest.mark.parametrize(
    ("kinds", "notes"),
    [
        ([Stop], []),
        ([ValueError, Stop], ["on_shed failed for 1 shed version(s)"]),
        ([ValueError, FrozenStop], []),
    ],
)
def test_release_stop_skips_the_rest(kinds: list[type[BaseException]], notes: list[str]) -> None:
    seen: list[rq.Shed[str]] = []
    errors = [kind() for kind in kinds]
    stop = errors[-1]
    q, held, ended = three_deferred(scripted(seen, errors))

    with pytest.raises(type(stop)) as exc_info:
        held.release()
    assert exc_info.value is stop
    assert getattr(stop, "__notes__", []) == notes
    assert stop.__cause__ is None
    assert tuple(seen) == ended.superseded[: len(errors)]

    # Before `ended` is read, because that drops the rows that a second delivery would use.
    assert held.release() == ended
    assert len(seen) == len(errors)
    assert q.held is None and held.ended == ended


def test_after_a_stop_later_calls_do_not_deliver_the_skipped_versions() -> None:
    seen: list[rq.Shed[str]] = []
    q, held, ended = three_deferred(scripted(seen, [Stop(), None, None]))

    with pytest.raises(Stop):
        held.release()
    assert seen == [ended.superseded[0]]

    # The next pull delivers nothing; the next publish and release deliver only their own sheds.
    next_held = q.pull(limit=1)
    assert seen == [ended.superseded[0]]

    q.publish("a", rank=3, payload="a3")
    a2 = rq.Shed("a", 2, "a2", rq.ShedReason.SUPERSEDED, None)
    assert seen == [ended.superseded[0], a2]

    q.publish("c", rank=3, payload="c3")
    next_held.release()
    c2 = rq.Shed("c", 2, "c2", rq.ShedReason.SUPERSEDED, None)
    assert seen == [ended.superseded[0], a2, c2]


@pytest.mark.parametrize("operation", ["publish", "release"])
@pytest.mark.parametrize("handled_kind", [RuntimeError, Stop])
def test_failing_on_shed_inside_except_sets_no_cause_and_adds_no_note(
    operation: str, handled_kind: type[BaseException]
) -> None:
    error = ValueError("boom")
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=scripted([], [error]))
    q.publish("a", rank=1, payload="a1")
    held = q.pull() if operation == "release" else None
    if held is not None:
        q.publish("a", rank=2, payload="a2")

    handled = handled_kind("outer")
    with pytest.raises(rq.OnShedFailed) as exc_info:
        try:
            raise handled
        except handled_kind:
            if held is not None:
                held.release()
            else:
                q.publish("a", rank=2, payload="a2")
    expected = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    assert exc_info.value.failures == ((expected, error),)
    assert exc_info.value.__cause__ is None
    assert not hasattr(handled, "__notes__")


def test_two_open_queues_call_only_their_own_on_shed() -> None:
    first_seen: list[rq.Shed[str]] = []
    second_seen: list[rq.Shed[str]] = []
    first: rq.RecordQueue[str] = rq.RecordQueue(on_shed=first_seen.append)
    second: rq.RecordQueue[str] = rq.RecordQueue(on_shed=second_seen.append)
    for q in (first, second):
        q.publish("a", rank=1, payload="a1")
    first_held, second_held = first.pull(), second.pull()
    for q in (first, second):
        q.publish("a", rank=2, payload="a2")

    # Each shedding call targets the queue that was not used last.
    deferred = rq.Shed("a", 2, "a2", rq.ShedReason.SUPERSEDED, None)
    held_v1 = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    first.publish("a", rank=3, payload="a3")
    assert first_seen == [deferred] and second_seen == []
    second.publish("a", rank=3, payload="a3")
    assert first_seen == [deferred] and second_seen == [deferred]
    first_held.release()
    assert first_seen == [deferred, held_v1] and second_seen == [deferred]
    second_held.release()
    assert first_seen == [deferred, held_v1] and second_seen == [deferred, held_v1]


@pytest.mark.parametrize("read_ended", [False, True])
def test_a_finalizer_that_releases_its_own_set_delivers_each_shed_once(read_ended: bool) -> None:
    class Payload:
        def __del__(self) -> None:
            if read_ended:
                _ = held.ended
            held.release()

    seen: list[rq.Shed[object]] = []
    q: rq.RecordQueue[object] = rq.RecordQueue(on_shed=seen.append)
    q.publish("x", rank=1, payload=Payload())
    q.publish("a", rank=1, payload=0)
    held = q.pull()
    held.ack("x")
    held.nack("a")
    ended = held.release()
    expected = rq.Shed("a", 1, 0, rq.ShedReason.NACKED, None)
    assert ended == rq.Ended((expected,), ())
    assert seen == [expected]


def test_reading_ended_during_a_release_skips_no_delivery() -> None:
    for moment in count():
        seen: list[rq.Shed[str]] = []
        q, held, ended = three_deferred(seen.append)

        def read(q: rq.RecordQueue[str] = q, held: rq.HeldSet[str] = held) -> None:
            if q.held is None:
                _ = held.ended

        ran = runs_during(held.release, read, moment)
        assert tuple(seen) == ended.superseded, moment
        if not ran:
            break
