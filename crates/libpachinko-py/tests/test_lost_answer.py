"""Calls that an exception interrupts, so that their answer is lost."""

import sys
from collections.abc import Callable
from datetime import timedelta
from itertools import count

import libpachinko as lp
import pytest


def interrupt(call: Callable[[], object], moment: int) -> None:
    """Call `call`, and raise `RecursionError` at its numbered function call or return, if any.

    The error says which one it was.
    """
    moments = count()

    def profile(_frame: object, event: str, function: object) -> None:
        if function is not sys.setprofile and next(moments) == moment:
            raise RecursionError(event, getattr(function, "__name__", None))

    sys.setprofile(profile)
    try:
        call()
    finally:
        sys.setprofile(None)


def shown(pocket: lp.Pocket[str]) -> object:
    states = pocket.is_queued, pocket.is_held, pocket.is_idle, pocket.parked
    keys = [key for key in ("a", "b", "new") if key in pocket]
    return states, pocket.position, keys, pocket.held_records, pocket.remembered_key_count


def queued() -> lp.Pocket[str]:
    """Return a pocket with "a" at 1 and "b" at 2. The next number is 3."""
    created = lp.Pocket.create("pocket", next_number=0, record_key="a", rank=1, payload="a1")
    created.pocket.publish("b", rank=1, next_number=2, payload="b1")
    return created.pocket


def held() -> lp.Pocket[str]:
    """Return the same pocket with "a" held."""
    pocket = queued()
    pocket.pull(1)
    return pocket


def nacked() -> lp.Pocket[str]:
    pocket = held()
    pocket.nack("a")
    return pocket


def parked() -> lp.Pocket[str]:
    pocket = nacked()
    pocket.end_hold(lp.Place.PARK)
    return pocket


def publish(pocket: lp.Pocket[str], next_number: int) -> lp.PocketPublished[str]:
    return pocket.publish("new", rank=1, next_number=next_number, payload="new1")


@pytest.mark.parametrize(
    ("start", "call"),
    [
        (queued, lambda pocket: publish(pocket, 3)),
        (parked, lambda pocket: publish(pocket, 3)),
        (queued, lambda pocket: pocket.pull(2)),
        (held, lambda pocket: pocket.pull(2)),
        (held, lambda pocket: pocket.ack("a")),
        (held, lambda pocket: pocket.nack("a")),
        (nacked, lambda pocket: pocket.end_hold(lp.Place.KEEP)),
        (nacked, lambda pocket: pocket.end_hold(lp.Place.MOVE, position=3)),
        (nacked, lambda pocket: pocket.end_hold(lp.Place.PARK)),
    ],
)
def test_an_interrupted_call_has_happened_or_it_has_not(
    start: Callable[[], lp.Pocket[str]], call: Callable[[lp.Pocket[str]], object]
) -> None:
    before = shown(start())
    completed = start()
    call(completed)
    after = shown(completed)
    happened = set()
    for moment in count():
        pocket = start()
        try:
            interrupt(lambda pocket=pocket: call(pocket), moment)
        except RecursionError:
            assert shown(pocket) in (before, after)
            happened.add(shown(pocket) == after)
        else:
            break
    assert happened == {False, True}


def test_an_interrupted_create_gives_no_pocket() -> None:
    payload = object()
    free = sys.getrefcount(payload)
    interrupted = set()
    for moment in count():
        try:
            interrupt(
                lambda: lp.Pocket.create(
                    "pocket", next_number=0, record_key="a", rank=1, payload=payload
                ),
                moment,
            )
        except RecursionError as error:
            interrupted.add(error.args)
        else:
            break
        assert sys.getrefcount(payload) == free
    # Before the native call and after it.
    assert interrupted >= {("c_call", "create"), ("c_return", "create")}


@pytest.mark.parametrize("start", [queued, parked])
def test_a_publish_can_be_made_again_two_numbers_later(start: Callable[[], lp.Pocket[str]]) -> None:
    refused = set()
    for moment in count():
        pocket = start()
        try:
            interrupt(lambda pocket=pocket: publish(pocket, 3), moment)
        except RecursionError:
            happened = "new" in pocket
            if happened:
                with pytest.raises(lp.EqualRank):
                    publish(pocket, 5)
            else:
                publish(pocket, 5)
            refused.add(happened)
            assert "new" in pocket and pocket.is_queued
        else:
            break
    assert refused == {False, True}


@pytest.mark.parametrize(
    ("pocket_key", "record_key", "rank", "shed"),
    [("p", "k", 2, [b"first"]), ("p", "k", 0, [b"second"]), ("p", "new", 1, []), ("q", "k", 1, [])],
)
def test_an_interrupted_publish_loses_no_version_of_a_board(
    pocket_key: str, record_key: str, rank: int, shed: list[bytes]
) -> None:
    def start() -> lp.Board:
        clock = lp.FakeClock()
        board = lp.Board.start(clock=clock)
        board.publish("p", "k", rank=1, payload=b"first")
        clock.advance(timedelta(hours=1))
        return board

    def publish(board: lp.Board) -> object:
        """Return the outcome, or the class of the refusal."""
        trace = lp.TraceContext("parent", "state")
        try:
            return board.publish(
                pocket_key, record_key, rank=rank, payload=b"second", trace_context=trace
            )
        except lp.EqualRank as refused:
            return type(refused)

    def shown(board: lp.Board) -> object:
        return board.latest, board.discards

    completed = start()
    before = shown(completed)
    first = publish(completed)
    after = shown(completed)
    assert [discard.payload for discard in completed.discards] == shed
    second = publish(completed)
    twice = shown(completed)
    # What the board shows, and what one more publish answers and leaves.
    not_happened, has_happened = (before, first, after), (after, second, twice)
    assert not_happened != has_happened
    happened = []
    for moment in count():
        board = start()
        try:
            interrupt(lambda board=board: publish(board), moment)
        except RecursionError:
            state = shown(board), publish(board), shown(board)
            assert state in (not_happened, has_happened)
            happened.append(state == has_happened)
        else:
            break
    assert set(happened) == {False, True}


@pytest.mark.parametrize(
    "refused",
    [
        lambda pocket: pocket.ack("a"),
        lambda pocket: publish(pocket, 2**63),
        lambda pocket: pocket.publish("a", rank=1, next_number=3, payload="equal"),
    ],
)
def test_a_refusal_whose_exception_cannot_be_made_is_an_ordinary_exception(
    refused: Callable[[lp.Pocket[str]], object], monkeypatch: pytest.MonkeyPatch
) -> None:
    pocket = queued()
    before = shown(pocket)
    # Python then fails to import the module that has the exceptions.
    monkeypatch.setitem(sys.modules, "libpachinko._exceptions", None)
    with pytest.raises(ModuleNotFoundError):
        refused(pocket)
    assert shown(pocket) == before
