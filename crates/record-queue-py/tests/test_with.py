"""Managing holds with `with` blocks and block-error delivery outcomes."""

import gc
import weakref
from collections.abc import Callable
from contextlib import suppress
from itertools import count
from typing import Literal

import pytest
import record_queue as rq
from helpers import FrozenStop, Stop, interrupt, runs_during, scripted


class Payload:
    """A weak-referenceable payload for lifetime checks."""


def assert_unchanged(
    caught: BaseException,
    expected: BaseException | None,
    *,
    cause: BaseException | None = None,
) -> None:
    assert expected is not None and caught is expected
    assert caught.__cause__ is cause and caught.__context__ is None
    assert caught.__suppress_context__ is (cause is not None)
    assert not hasattr(caught, "__notes__")


def three_mixed(
    on_shed: Callable[[rq.Shed[str]], None],
) -> tuple[rq.RecordQueue[str], rq.HeldSet[str], tuple[rq.Shed[str], ...], rq.Ended[str]]:
    """Return a queue, an open hold of three keys, the shed order, and the expected `Ended`."""
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=on_shed)
    for key in ("c", "a", "b"):
        q.publish(key, rank=1, payload=f"{key}1")
    held = q.pull()
    q.publish("c", rank=2, payload="c2")
    held.nack("a", note="bad")
    q.publish("b", rank=2, payload="b2")
    shed = (
        rq.Shed("c", 1, "c1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("a", 1, "a1", rq.ShedReason.NACKED, "bad"),
        rq.Shed("b", 1, "b1", rq.ShedReason.SUPERSEDED, None),
    )
    return q, held, shed, rq.Ended((shed[1],), (shed[0], shed[2]))


@pytest.mark.parametrize("error_kind", [None, ValueError, Stop])
@pytest.mark.parametrize("with_callback", [False, True])
def test_open_hold_exits_without_delivery(
    error_kind: type[BaseException] | None, with_callback: bool
) -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append if with_callback else None)
    q.publish("a", rank=1, payload="a1")
    held = q.pull()
    error = error_kind("boom") if error_kind is not None else None
    try:
        with held:
            if not with_callback:
                q.publish("a", rank=2, payload="a2")
            if error is not None:
                raise error
    except BaseException as caught:
        assert_unchanged(caught, error)
    else:
        assert error is None

    shed = () if with_callback else (rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),)
    assert q.held is None and held.ended == rq.Ended((), shed) and seen == []


@pytest.mark.parametrize("error_kind", [None, ValueError, Stop])
@pytest.mark.parametrize("kind", ["released_inside", "empty"])
def test_already_ended_hold_exits_without_ending_again(
    error_kind: type[BaseException] | None, kind: str
) -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
    if kind == "empty":
        held = q.pull()
        q.publish("a", rank=1, payload="a1")
    else:
        q.publish("a", rank=1, payload="a1")
        held = q.pull()
        q.publish("a", rank=2, payload="a2")

    error = error_kind("boom") if error_kind is not None else None
    later: rq.HeldSet[str] | None = None
    try:
        with held as entered:
            assert entered is held
            if kind == "released_inside":
                held.release()
            # A new open hold proves `__exit__` does not end the queue again.
            later = q.pull()
            if error is not None:
                raise error
    except BaseException as caught:
        assert_unchanged(caught, error)
    else:
        assert error is None

    assert later is not None and q.held is later
    assert len(seen) == (0 if kind == "empty" else 1)
    later.release()


def test_a_failed_release_inside_a_block_is_raised_unchanged() -> None:
    seen: list[rq.Shed[str]] = []
    error = ValueError("one")
    q, held, shed, ended = three_mixed(scripted(seen, [error, None, None]))
    inner: list[rq.OnShedFailed] = []
    with pytest.raises(rq.OnShedFailed) as exc_info, held:
        try:
            held.release()
        except rq.OnShedFailed as failed:
            inner.append(failed)
            raise

    raised = exc_info.value
    assert raised is inner[0] and raised.failures == ((shed[0], error),)
    assert type(raised) is rq.OnShedFailed
    assert raised.__notes__ == ["'c'@1: ValueError: one"]
    assert raised.__cause__ is None and raised.__context__ is None
    assert not raised.__suppress_context__
    assert tuple(seen) == shed
    assert q.held is None and held.ended == ended


def test_with_block_example() -> None:
    seen: list[rq.Shed[str]] = []
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=seen.append)
    q.publish("a", rank=1, payload="a1")
    q.publish("b", rank=1, payload="b1")
    q.publish("c", rank=1, payload="c1")

    boom = ValueError("boom")
    with pytest.raises(ValueError) as exc_info, q.pull(limit=3) as held:
        q.publish("a", rank=2, payload="a2")  # unsettled deferred -> SUPERSEDED
        held.nack("b", note="bad")  # NACKED
        q.publish("c", rank=2, payload="c2")  # unsettled deferred -> SUPERSEDED
        raise boom
    assert exc_info.value is boom

    assert seen == [
        rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None),
        rq.Shed("b", 1, "b1", rq.ShedReason.NACKED, "bad"),
        rq.Shed("c", 1, "c1", rq.ShedReason.SUPERSEDED, None),
    ]
    assert held.ended == rq.Ended(dead_letters=(seen[1],), superseded=(seen[0], seen[2]))


@pytest.mark.parametrize("block_kind", [None, LookupError, Stop])
def test_outcome_matrix_all_callbacks_return(block_kind: type[BaseException] | None) -> None:
    seen: list[rq.Shed[str]] = []
    q, held, shed, ended = three_mixed(scripted(seen, [None, None, None]))
    block = block_kind("block") if block_kind is not None else None
    cause = KeyError("cause") if block_kind is LookupError else None
    if block is not None and cause is not None:
        block.__cause__ = cause
    try:
        with held:
            if block is not None:
                raise block
    except BaseException as caught:
        assert_unchanged(caught, block, cause=cause)
    else:
        assert block is None

    assert tuple(seen) == shed
    assert q.held is None and held.ended == ended


@pytest.mark.parametrize("block_kind", [None, LookupError])
def test_outcome_matrix_callback_errors_without_block_stop(
    block_kind: type[BaseException] | None,
) -> None:
    seen: list[rq.Shed[str]] = []
    err1, err3 = ValueError("one"), RuntimeError("three")
    q, held, shed, ended = three_mixed(scripted(seen, [err1, None, err3]))
    block = block_kind("block") if block_kind is not None else None
    cause = KeyError("cause") if block is not None else None
    if block is not None and cause is not None:
        block.__cause__ = cause
    with pytest.raises(rq.OnShedFailed) as exc_info, held:
        if block is not None:
            raise block

    raised = exc_info.value
    assert type(raised) is rq.OnShedFailed
    assert raised.failures == ((shed[0], err1), (shed[2], err3))
    assert raised.__notes__ == ["'c'@1: ValueError: one", "'b'@1: RuntimeError: three"]
    assert raised.__cause__ is block
    assert raised.__context__ is block
    assert raised.__suppress_context__ is (block is not None)
    if block is not None:
        assert_unchanged(block, block, cause=cause)
    assert tuple(seen) == shed
    assert q.held is None and held.ended == ended


@pytest.mark.parametrize(
    ("block_kind", "notes"),
    [(Stop, ["earlier", "on_shed failed for 2 shed version(s)"]), (FrozenStop, [])],
)
def test_outcome_matrix_callback_errors_under_block_stop(
    block_kind: type[BaseException], notes: list[str]
) -> None:
    seen: list[rq.Shed[str]] = []
    err1, err3 = ValueError("one"), RuntimeError("three")
    q, held, shed, ended = three_mixed(scripted(seen, [err1, None, err3]))
    block = block_kind()
    if block_kind is Stop:
        block.add_note("earlier")
    with pytest.raises(block_kind) as exc_info, held:
        raise block

    raised = exc_info.value
    assert raised is block
    assert raised.__cause__ is None and raised.__context__ is None
    assert not raised.__suppress_context__
    assert getattr(raised, "__notes__", []) == notes
    assert tuple(seen) == shed
    assert q.held is None and held.ended == ended


def test_a_block_stop_survives_a_callback_error_that_cannot_be_formatted() -> None:
    seen: list[rq.Shed[str]] = []
    # `traceback` cannot print a line number this long.
    error = SyntaxError("bad", ("file", 10**5000, 1, "text"))
    q, held, shed, ended = three_mixed(scripted(seen, [error, None, None]))
    block = Stop("block")
    with pytest.raises(Stop) as exc_info, held:
        raise block
    assert exc_info.value is block and block.__context__ is None
    assert block.__notes__ == ["on_shed failed for 1 shed version(s)"]
    assert tuple(seen) == shed
    assert q.held is None and held.ended == ended


@pytest.mark.parametrize("block_kind", [None, LookupError, Stop])
@pytest.mark.parametrize(
    ("cb_kinds", "notes"),
    [
        ([Stop], ["earlier"]),
        ([ValueError, Stop], ["earlier", "on_shed failed for 1 shed version(s)"]),
        ([ValueError, FrozenStop], []),
    ],
)
def test_outcome_matrix_callback_stop_skips_tail(
    block_kind: type[BaseException] | None,
    cb_kinds: list[type[BaseException]],
    notes: list[str],
) -> None:
    seen: list[rq.Shed[str]] = []
    errors = [kind() for kind in cb_kinds]
    cb_stop = errors[-1]
    if notes:
        cb_stop.add_note("earlier")
    q, held, shed, ended = three_mixed(scripted(seen, errors))
    block = block_kind("block") if block_kind is not None else None
    with pytest.raises(type(cb_stop)) as exc_info, held:
        if block is not None:
            raise block

    raised = exc_info.value
    assert raised is cb_stop and type(raised) is cb_kinds[-1]
    assert raised.__cause__ is None
    assert raised.__context__ is block
    assert not raised.__suppress_context__
    assert getattr(raised, "__notes__", []) == notes
    if block is not None:
        assert_unchanged(block, block)
    assert tuple(seen) == shed[: len(errors)]
    assert q.held is None and held.ended == ended


@pytest.mark.parametrize("block_kind", [None, LookupError, Stop, FrozenStop])
@pytest.mark.parametrize(
    "cb_kinds",
    [
        (None, None),
        (ValueError, None),
        (Stop,),
        (ValueError, Stop),
        ("reraise", None),
        (ValueError, "reraise"),
    ],
)
def test_no_exit_outcome_leaks_payloads_in_a_reference_cycle(
    block_kind: type[BaseException] | None,
    cb_kinds: tuple[type[BaseException] | Literal["reraise"] | None, ...],
) -> None:
    kinds = iter(cb_kinds)

    def on_shed(_: rq.Shed[Payload | None]) -> None:
        kind = next(kinds)
        if kind == "reraise":
            raise
        if kind is not None:
            raise kind()

    q: rq.RecordQueue[Payload | None] = rq.RecordQueue(on_shed=on_shed)
    refs: list[weakref.ref[Payload]] = []
    gc.disable()
    try:
        for key in "ab":
            payload = Payload()
            refs.append(weakref.ref(payload))
            q.publish(key, rank=1, payload=payload)
        del payload
        with suppress(BaseException), q.pull():
            for key in "ab":
                q.publish(key, rank=2, payload=None)
            if block_kind is not None:
                raise block_kind()
        assert [ref() for ref in refs] == [None, None]
    finally:
        gc.enable()


def test_failed_publish_delivery_does_not_leak_payload_in_a_reference_cycle() -> None:
    def on_shed(_: rq.Shed[Payload | None]) -> None:
        raise ValueError("fail")

    gc.disable()
    try:
        payload = Payload()
        ref = weakref.ref(payload)
        q: rq.RecordQueue[Payload | None] = rq.RecordQueue(on_shed=on_shed)
        q.publish("a", rank=1, payload=payload)
        del payload
        with suppress(rq.OnShedFailed):
            q.publish("a", rank=2, payload=None)
        assert ref() is None
    finally:
        gc.enable()


@pytest.mark.parametrize("block_kind", [None, LookupError, Stop])
def test_a_with_exit_that_an_exception_interrupts_leaves_the_set_open_or_ended(
    block_kind: type[BaseException] | None,
) -> None:
    states: set[bool] = set()
    initial = [
        ("c", 1, "c1", rq.Mark.UNSETTLED),
        ("a", 1, "a1", rq.Mark.NACKED),
        ("b", 1, "b1", rq.Mark.UNSETTLED),
    ]
    for moment in count():
        seen: list[rq.Shed[str]] = []
        q, held, _, ended = three_mixed(seen.append)

        def exit_block(
            held: rq.HeldSet[str] = held, block_kind: type[BaseException] | None = block_kind
        ) -> None:
            with held:
                if block_kind is not None:
                    raise block_kind("block")

        fired = False

        def fail() -> None:
            nonlocal fired
            fired = True
            interrupt()

        try:
            runs_during(exit_block, fail, moment)
        except BaseException as exc:
            if not fired:
                assert block_kind is not None and type(exc) is block_kind
                break
        else:
            if not fired:
                break

        try:
            q.pull(0)
        except rq.AlreadyHeld:
            core_open = True
        else:
            core_open = False
        was_open = q.held is held
        assert was_open is core_open, moment
        if was_open:
            assert [(r.key, r.rank, r.payload, r.mark) for r in held] == initial, moment
            with pytest.raises(rq.HeldSetOpen):
                _ = held.ended
        else:
            assert q.held is None and len(held) == 0 and list(held) == [], moment
            with pytest.raises(rq.HeldSetEnded):
                held.pull("1")  # type: ignore
            assert held.ended == ended, moment
        assert held.release() == held.ended == ended, moment
        assert q.held is None, moment
        assert [(r.key, r.rank) for r in q.pull()] == [("c", 2), ("b", 2)], moment
        states.add(was_open)
    assert states == {True, False}


@pytest.mark.parametrize("block_kind", [None, LookupError, Stop])
def test_after_a_stop_in_with_exit_later_calls_do_not_deliver_the_skipped_versions(
    block_kind: type[BaseException] | None,
) -> None:
    seen: list[rq.Shed[str]] = []
    q, held, shed, ended = three_mixed(scripted(seen, [Stop(), None, None, None]))

    with pytest.raises(Stop), held:
        if block_kind is not None:
            raise block_kind("block")
    assert seen == [shed[0]] and held.ended == ended

    next_held = q.pull(limit=1)
    assert seen == [shed[0]]

    q.publish("b", rank=3, payload="b3")
    b2 = rq.Shed("b", 2, "b2", rq.ShedReason.SUPERSEDED, None)
    assert seen == [shed[0], b2]

    q.publish("c", rank=3, payload="c3")
    next_held.release()
    c2 = rq.Shed("c", 2, "c2", rq.ShedReason.SUPERSEDED, None)
    assert seen == [shed[0], b2, c2]

    with held:
        pass
    assert seen == [shed[0], b2, c2]

    with q.pull(limit=1):
        q.publish("c", rank=4, payload="c4")
    c3 = rq.Shed("c", 3, "c3", rq.ShedReason.SUPERSEDED, None)
    assert seen == [shed[0], b2, c2, c3]


@pytest.mark.parametrize("handled_kind", [RuntimeError, Stop])
def test_failing_on_shed_in_with_block_inside_except_sets_no_cause_and_adds_no_note(
    handled_kind: type[BaseException],
) -> None:
    error = ValueError("boom")
    q: rq.RecordQueue[str] = rq.RecordQueue(on_shed=scripted([], [error]))
    q.publish("a", rank=1, payload="a1")
    held = q.pull()
    q.publish("a", rank=2, payload="a2")

    handled = handled_kind("outer")
    with pytest.raises(rq.OnShedFailed) as exc_info:
        try:
            raise handled
        except handled_kind:
            with held:
                pass
    expected = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    raised = exc_info.value
    assert type(raised) is rq.OnShedFailed and raised.failures == ((expected, error),)
    assert raised.__cause__ is None and raised.__context__ is handled
    assert not raised.__suppress_context__ and not hasattr(handled, "__notes__")


@pytest.mark.parametrize("block_kind", [None, Stop])
def test_two_open_queues_with_exits_end_only_their_own_set_and_on_shed(
    block_kind: type[BaseException] | None,
) -> None:
    first_seen: list[rq.Shed[str]] = []
    second_seen: list[rq.Shed[str]] = []
    first: rq.RecordQueue[str] = rq.RecordQueue(on_shed=first_seen.append)
    second: rq.RecordQueue[str] = rq.RecordQueue(on_shed=second_seen.append)
    for q in (first, second):
        q.publish("a", rank=1, payload="a1")
    first_held, second_held = first.pull(), second.pull()
    for q in (first, second):
        q.publish("a", rank=2, payload="a2")

    shed = rq.Shed("a", 1, "a1", rq.ShedReason.SUPERSEDED, None)
    # Exit the queue that was not used last.
    if block_kind is None:
        with first_held:
            pass
    else:
        with pytest.raises(block_kind), first_held:
            raise block_kind("first")
    assert first.held is None and second.held is second_held
    assert first_seen == [shed] and second_seen == []

    if block_kind is None:
        with second_held:
            pass
    else:
        with pytest.raises(block_kind), second_held:
            raise block_kind("second")
    assert second.held is None
    assert first_seen == [shed] and second_seen == [shed]


def test_releasing_during_a_block_stop_exit_delivers_each_version_once() -> None:
    for moment in count():
        seen: list[rq.Shed[str]] = []
        q, held, shed, ended = three_mixed(seen.append)
        block = Stop("block")
        caught: list[BaseException] = []

        def run_stop(
            held: rq.HeldSet[str] = held, block: Stop = block, caught: list[BaseException] = caught
        ) -> None:
            try:
                with held:
                    raise block
            except Stop as exc:
                caught.append(exc)

        ran = runs_during(run_stop, held.release, moment)
        assert caught == [block] and caught[0] is block, moment
        assert tuple(seen) == shed, moment
        assert q.held is None and held.ended == ended, moment
        if not ran:
            break
