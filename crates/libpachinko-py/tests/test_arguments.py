"""What a call makes of its arguments before it reaches the pocket."""

from collections.abc import Callable
from types import SimpleNamespace
from typing import Any, Never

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
