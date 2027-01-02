"""What a call makes of its arguments before it reaches the pocket."""

from collections.abc import Callable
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


# Each of these has one wrong type, and a wrong value wherever there is room for one.
@pytest.mark.parametrize(
    "call",
    [
        lambda p: create(key=b"p", record_key=BROKEN, rank=TOO_BIG, next_number=TOO_BIG),
        lambda p: create(key=BROKEN, record_key=1, rank=TOO_BIG, next_number=TOO_BIG),
        lambda p: create(key=BROKEN, record_key=BROKEN, rank="1", next_number=TOO_BIG),
        lambda p: create(key=BROKEN, record_key=BROKEN, rank=Index(), next_number=TOO_BIG),
        lambda p: create(key=BROKEN, record_key=BROKEN, rank=TOO_BIG, next_number=1.0),
        lambda p: create(key=BROKEN, record_key=BROKEN, rank=TOO_BIG, next_number=Index()),
        lambda p: create(key=BROKEN, rank_memory="every_key"),
        lambda p: p.publish(1, rank=TOO_BIG, next_number=TOO_BIG, payload="v"),
        lambda p: p.publish(BROKEN, rank=Index(), next_number=TOO_BIG, payload="v"),
        lambda p: p.publish(BROKEN, rank=TOO_BIG, next_number=Index(), payload="v"),
        lambda p: p.pull(None),
        lambda p: p.pull(Index()),
        lambda p: p.ack(1),
        lambda p: p.nack(None),
        lambda p: p.end_hold("keep"),
        lambda p: p.end_hold(lp.PocketFate.PARKED),
        lambda p: p.end_hold(lp.Place.MOVE, position=Index()),
        lambda p: p.end_hold(lp.Place.KEEP, position="1"),
        # The position has to come with MOVE, and only with it.
        lambda p: p.end_hold(lp.Place.MOVE),
        lambda p: p.end_hold(lp.Place.KEEP, position=TOO_BIG),
        lambda p: p.end_hold(lp.Place.PARK, position=1),
    ],
)
def test_a_wrong_type_is_refused_before_any_wrong_value(call: Callable[[Any], object]) -> None:
    pocket = create().pocket
    with pytest.raises(TypeError):
        call(pocket)
    assert (pocket.is_queued, pocket.position, len(pocket)) == (True, 0, 1)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"key": BROKEN, "record_key": BROKEN, "rank": TOO_BIG}, UnicodeEncodeError),
        ({"record_key": BROKEN, "rank": TOO_BIG, "next_number": TOO_BIG}, UnicodeEncodeError),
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
