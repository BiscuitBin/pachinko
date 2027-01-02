"""What a call makes of its arguments before it reaches the pocket or the board."""

from collections.abc import Callable
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any, Never
from unittest.mock import Mock

import libpachinko as lp
import pytest

TOO_BIG = 2**63
BROKEN = "\ud800"


class Index:
    """Converts to an int, but is not one."""

    def __index__(self) -> int:
        return 1


def fails(*_: object) -> Never:
    raise AssertionError("the package ran the caller's code")


class Int(int):
    """An int that fails as soon as its own code runs."""

    __index__ = __int__ = __eq__ = __lt__ = __le__ = __gt__ = __ge__ = fails
    __bool__ = __hash__ = __repr__ = __str__ = fails


class Length:
    """Compares like a `timedelta`, but is not one."""

    def __lt__(self, _: object) -> bool:
        return False


class Moment:
    """Has a time zone and subtracts like a `datetime`, but is not one."""

    def utcoffset(self) -> timedelta:
        return timedelta(0)

    def __sub__(self, _: object) -> timedelta:
        return timedelta(0)


class Trace(lp.TraceContext):
    """A subclass, which a board could not give back."""


class Untouchable:
    """An object that fails as soon as its own code runs."""

    __eq__ = __bool__ = __hash__ = __repr__ = __str__ = fails


def create(**changes: Any) -> lp.PocketCreated[Any]:
    arguments: dict[str, Any] = {
        "key": "pocket",
        "next_number": 0,
        "record_key": "k",
        "rank": 1,
        "payload": "v",
    }
    return lp.Pocket.create(**arguments | changes)


# Each row of the next two tests has one wrong type, and a wrong value wherever there is room.
@pytest.mark.parametrize(
    "changes",
    [
        dict(key=b"p", record_key=BROKEN, rank=TOO_BIG, next_number=TOO_BIG),
        dict(key=BROKEN, record_key=1, rank=TOO_BIG, next_number=TOO_BIG),
        dict(key=BROKEN, record_key=BROKEN, rank="1", next_number=TOO_BIG),
        dict(key=BROKEN, record_key=BROKEN, rank=Index(), next_number=TOO_BIG),
        dict(key=BROKEN, record_key=BROKEN, rank=TOO_BIG, next_number=1.0),
        dict(key=BROKEN, record_key=BROKEN, rank=TOO_BIG, next_number=Index()),
        dict(key=BROKEN, rank_memory="every_key"),
        dict(key=BROKEN, rank_memory=SimpleNamespace(value="every_key")),
    ],
)
def test_a_create_refuses_a_wrong_type_before_anything_else(changes: dict[str, Any]) -> None:
    with pytest.raises(TypeError):
        create(**changes)


@pytest.mark.parametrize(
    "call",
    [
        lambda p: p.publish(1, rank=TOO_BIG, next_number=TOO_BIG, payload="v"),
        lambda p: p.publish(BROKEN, rank=Index(), next_number=TOO_BIG, payload="v"),
        lambda p: p.publish(BROKEN, rank=TOO_BIG, next_number=Index(), payload="v"),
        lambda p: p.pull(None),
        lambda p: p.pull(Index()),
        lambda p: p.ack(1),
        lambda p: p.nack(None),
        lambda p: p.end_hold("keep"),
        lambda p: p.end_hold(lp.PocketFate.PARKED),
        lambda p: p.end_hold(SimpleNamespace(value="keep")),
        lambda p: p.end_hold(lp.Place.MOVE, position=Index()),
        lambda p: p.end_hold(lp.Place.KEEP, position="1"),
        # The position has to come with MOVE, and only with it.
        lambda p: p.end_hold(lp.Place.MOVE),
        lambda p: p.end_hold(lp.Place.KEEP, position=TOO_BIG),
        lambda p: p.end_hold(lp.Place.PARK, position=1),
    ],
)
@pytest.mark.parametrize("state", ["is_queued", "is_held", "parked"])
def test_a_call_refuses_a_wrong_type_before_anything_else(
    call: Callable[[Any], object], state: str
) -> None:
    pocket = create().pocket
    if state != "is_queued":
        pocket.pull(1)
    if state == "parked":
        pocket.end_hold(lp.Place.PARK)
    before = pocket.position, pocket.held_records
    with pytest.raises(TypeError):
        call(pocket)
    assert getattr(pocket, state) and (pocket.position, pocket.held_records) == before


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"key": BROKEN, "record_key": BROKEN, "rank": TOO_BIG}, UnicodeEncodeError),
        ({"record_key": BROKEN, "rank": TOO_BIG, "next_number": TOO_BIG}, UnicodeEncodeError),
        ({"record_key": BROKEN, "next_number": TOO_BIG}, UnicodeEncodeError),
        ({"rank": TOO_BIG, "next_number": TOO_BIG}, lp.RankOutOfRange),
        ({"rank": -TOO_BIG - 1}, lp.RankOutOfRange),
        ({"next_number": TOO_BIG}, lp.NumberOutOfRange),
        ({"next_number": -TOO_BIG - 1}, lp.NumberOutOfRange),
        ({"next_number": TOO_BIG - 1}, lp.NumberOutOfRange),
    ],
)
def test_a_create_checks_its_keys_then_the_rank_then_the_number(
    changes: dict[str, Any], error: type[Exception]
) -> None:
    with pytest.raises(error):
        create(**changes)


def test_a_create_names_the_pockets_key_if_both_keys_are_broken() -> None:
    with pytest.raises(UnicodeEncodeError) as caught:
        create(key="\ud801", record_key="\ud802")
    assert caught.value.object == "\ud801"


def test_the_whole_signed_64_bit_range_is_accepted() -> None:
    lowest, highest = -TOO_BIG, TOO_BIG - 1
    pocket = create(rank=lowest, next_number=lowest).pocket
    assert pocket.position == lowest
    # The last number, while the pocket is queued and while it is held.
    assert pocket.publish("a", rank=highest, next_number=highest, payload="v").used == 1
    assert [record.rank for record in pocket.pull(1)] == [lowest]
    assert pocket.publish("b", rank=1, next_number=highest, payload="v").used == 1
    for position in (highest, lowest):
        pocket.end_hold(lp.Place.MOVE, position=position)
        assert pocket.position == position
        pocket.pull(1)


def test_an_int_of_a_subclass_is_read_without_its_own_code() -> None:
    pocket = create(rank=True, next_number=Int(0)).pocket
    assert pocket.publish("other", rank=Int(1), next_number=Int(2), payload="v").used == 1
    with pytest.raises(lp.RankOutOfRange):
        pocket.publish("k", rank=Int(TOO_BIG), next_number=3, payload="v")
    assert pocket.pull(Int(-TOO_BIG - 1)) == []
    assert [record.key for record in pocket.pull(Int(1))] == ["k"]
    assert [record.key for record in pocket.pull(Int(TOO_BIG))] == ["other"]
    pocket.end_hold(lp.Place.MOVE, position=Int(3))
    assert pocket.position == 3


def test_a_payload_and_a_note_come_back_unread() -> None:
    payload, newer, note = Untouchable(), Untouchable(), Untouchable()
    pocket = create(payload=payload).pocket
    [held] = pocket.pull(1)
    assert held.payload is payload
    pocket.publish("k", rank=2, next_number=2, payload=newer)
    pocket.nack("k", note=note)
    [shed] = pocket.end_hold(lp.Place.KEEP).shed
    assert shed.payload is payload and shed.note is note
    [held] = pocket.pull(1)
    assert held.payload is newer


# Each case in the next three tests supplies a wrong type. Some also supply an invalid value.
@pytest.mark.parametrize(
    "changes",
    [
        dict(clock=None, max_pull_batch=0),
        dict(clock=SimpleNamespace(now=lp.FakeClock().now), max_pull_batch=0),
        dict(clock=Mock(spec=lp.FakeClock), max_pull_batch=0),
        dict(max_pull_batch=0, lease_ttl=Length()),
        dict(max_pull_batch=0, discard_ttl=Length()),
        dict(max_pull_batch=0, dead_letter_ttl=1),
    ],
)
def test_a_start_refuses_a_wrong_type_before_any_bound(changes: dict[str, Any]) -> None:
    arguments: dict[str, Any] = {"clock": lp.FakeClock()}
    with pytest.raises(TypeError):
        lp.Board.start(**arguments | changes)


@pytest.mark.parametrize("value", ["1", 1.0, Index(), Mock(spec=int), Mock(spec=timedelta)])
@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("max_consecutive_expiries", "int"),
        ("max_pull_batch", "int"),
        ("lease_ttl", "timedelta"),
        ("discard_ttl", "timedelta"),
        ("dead_letter_ttl", "timedelta"),
    ],
)
def test_a_start_names_the_setting_of_a_wrong_type(name: str, kind: str, value: Any) -> None:
    arguments: dict[str, Any] = {"clock": lp.FakeClock(), "lease_ttl": timedelta(days=-1)}
    with pytest.raises(TypeError, match=f"^{name} must be {kind} or None$"):
        lp.Board.start(**arguments | {name: value})


@pytest.mark.parametrize(
    "changes",
    [
        dict(pocket_key=b"p"),
        dict(record_key=None),
        dict(rank="1"),
        dict(rank=1.0),
        dict(rank=Index()),
        dict(payload=bytearray(b"v")),
        dict(payload=memoryview(b"v")),
        dict(payload="v"),
        dict(payload=[1, 2]),
        dict(trace_context=("parent", None)),
        dict(trace_context="parent"),
        dict(trace_context=Trace("parent")),
        dict(trace_context=Mock(spec=lp.TraceContext, traceparent="parent", tracestate=None)),
    ],
)
def test_a_board_refuses_a_wrong_type_before_anything_else(changes: dict[str, Any]) -> None:
    board = lp.Board.start(clock=lp.FakeClock())
    arguments: dict[str, Any] = {
        "pocket_key": BROKEN,
        "record_key": BROKEN,
        "rank": TOO_BIG,
        "payload": b"v",
    }
    with pytest.raises(TypeError):
        board.publish(**arguments | changes)


@pytest.mark.parametrize(
    "call",
    [
        lambda clock: clock.advance(1),
        lambda clock: clock.advance(Length()),
        lambda clock: clock.set(Moment()),
        lambda clock: clock.set(date(1970, 1, 2)),
    ],
)
def test_a_clock_refuses_a_wrong_type(call: Callable[[Any], object]) -> None:
    clock = lp.FakeClock()
    clock.advance(timedelta(hours=1))
    before = clock.now()
    with pytest.raises(TypeError):
        call(clock)
    assert clock.now() == before


@pytest.mark.parametrize(
    ("texts", "error"),
    [
        ((b"a",), TypeError),
        ((BROKEN, 1), TypeError),
        ((BROKEN, Mock(spec=str)), TypeError),
        ((BROKEN,), UnicodeEncodeError),
        (("a", BROKEN), UnicodeEncodeError),
    ],
)
def test_a_trace_context_is_text_with_a_utf_8_form(
    texts: tuple[Any, ...], error: type[Exception]
) -> None:
    with pytest.raises(error):
        lp.TraceContext(*texts)


def test_a_board_reads_an_int_of_a_subclass_without_its_own_code() -> None:
    clock = lp.FakeClock()
    limits: list[Any] = [Int(TOO_BIG), Int(1), True]
    for limit in limits:
        lp.Board.start(clock=clock, max_consecutive_expiries=limit, max_pull_batch=limit)
    with pytest.raises(lp.ConfigRefused):
        lp.Board.start(clock=clock, max_pull_batch=Int(-TOO_BIG - 1))
    board = lp.Board.start(clock=clock)
    for rank in (Int(-TOO_BIG), True, Int(TOO_BIG - 1)):
        board.publish("p", "k", rank=rank, payload=b"")
    with pytest.raises(lp.RankOutOfRange):
        board.publish("p", "k", rank=Int(TOO_BIG), payload=b"")
    ranks = [discard.rank for discard in board.discards]
    assert ranks == [-TOO_BIG, 1] and {type(rank) for rank in ranks} == {int}
