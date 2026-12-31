"""Delivering shed versions to `on_shed` on publish and release."""

import pytest
import record_queue as rq


class Stop(BaseException):
    """A non-`Exception` stop signal."""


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
    assert seen == [rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)]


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
