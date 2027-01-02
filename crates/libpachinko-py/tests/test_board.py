"""What a board and its clock do, beyond the session in `test_session.py`."""

import copy
import pickle
from dataclasses import FrozenInstanceError, fields
from datetime import UTC, datetime, timedelta, timezone, tzinfo
from typing import Any

import libpachinko as lp
import pytest

MIDNIGHT = datetime(1970, 1, 1, tzinfo=UTC)
LAST = datetime.max.replace(tzinfo=UTC)
MILLISECOND = timedelta(milliseconds=1)
MICROSECOND = timedelta(microseconds=1)
HOUR = timedelta(hours=1)


def shed_one(discard_ttl: timedelta | None) -> lp.Discard:
    """Return a discard with this time to live, shed one second after midnight."""
    clock = lp.FakeClock()
    clock.advance(timedelta(seconds=1))
    board = lp.Board.start(clock=clock, discard_ttl=discard_ttl)
    board.publish("p", "k", rank=1, payload=b"")
    board.publish("p", "k", rank=0, payload=b"")
    (discard,) = board.discards
    assert discard.shed_at == MIDNIGHT + timedelta(seconds=1)
    return discard


def test_a_refused_start_names_every_broken_bound_in_order() -> None:
    with pytest.raises(lp.ConfigRefused) as refused:
        lp.Board.start(
            clock=lp.FakeClock(),
            dead_letter_ttl=-MICROSECOND,
            discard_ttl=-MICROSECOND,
            lease_ttl=-MICROSECOND,
            max_pull_batch=-(2**70),
            max_consecutive_expiries=0,
        )
    assert refused.value.broken_bounds == tuple(lp.ConfigBound)
    assert all(bound.name in str(refused.value) for bound in lp.ConfigBound)
    copied = pickle.loads(pickle.dumps(refused.value))
    assert copied.broken_bounds == refused.value.broken_bounds


@pytest.mark.parametrize(
    ("setting", "bound"),
    [
        (dict(max_consecutive_expiries=-(2**70)), lp.ConfigBound.EXPIRY_LIMIT_POSITIVE),
        (dict(max_pull_batch=0), lp.ConfigBound.PULL_BATCH_POSITIVE),
        (dict(lease_ttl=-MICROSECOND), lp.ConfigBound.LEASE_TTL_NON_NEGATIVE),
        (dict(discard_ttl=-MICROSECOND), lp.ConfigBound.DISCARD_TTL_NON_NEGATIVE),
        (dict(dead_letter_ttl=-MICROSECOND), lp.ConfigBound.DEAD_LETTER_TTL_NON_NEGATIVE),
    ],
)
def test_each_bound_is_broken_alone(setting: dict, bound: lp.ConfigBound) -> None:
    with pytest.raises(lp.ConfigRefused) as refused:
        lp.Board.start(clock=lp.FakeClock(), **setting)
    assert refused.value.broken_bounds == (bound,)


def test_settings_at_their_bounds_start_a_board() -> None:
    zero = timedelta(0)
    board = lp.Board.start(
        clock=lp.FakeClock(),
        lease_ttl=zero,
        max_consecutive_expiries=1,
        max_pull_batch=2**70,
        discard_ttl=zero,
        dead_letter_ttl=zero,
    )
    assert (board.latest, board.discards) == (MIDNIGHT, ())


@pytest.mark.parametrize(
    ("discard_ttl", "length"),
    [
        (None, 12 * HOUR),
        (timedelta(0), timedelta(0)),
        (999 * MICROSECOND, timedelta(0)),
        (1999 * MICROSECOND, MILLISECOND),
    ],
)
def test_a_discard_expires_after_the_whole_milliseconds_of_its_ttl(
    discard_ttl: timedelta | None, length: timedelta
) -> None:
    discard = shed_one(discard_ttl)
    assert discard.expires_at - discard.shed_at == length


def test_a_time_after_the_year_9999_reads_as_the_last_datetime() -> None:
    assert shed_one(timedelta.max).expires_at == LAST
    clock = lp.FakeClock()
    clock.set(LAST)
    assert clock.now() == LAST - 999 * MICROSECOND
    clock.advance(MILLISECOND)
    assert clock.now() == LAST
    # More than enough to reach the largest time of the clock.
    for _ in range(300):
        clock.advance(timedelta.max)
    assert clock.now() == LAST


def test_a_clock_drops_the_part_of_a_millisecond_at_each_call() -> None:
    clock = lp.FakeClock()
    clock.advance(500 * MICROSECOND)
    clock.advance(by=500 * MICROSECOND)
    assert clock.now() == MIDNIGHT
    clock.set(moment=MIDNIGHT + 1999 * MICROSECOND)
    assert clock.now() == MIDNIGHT + MILLISECOND


def test_a_clock_is_set_to_an_instant_whatever_its_offset() -> None:
    ahead, behind = timezone(HOUR), timezone(-HOUR)
    clock = lp.FakeClock()
    for moment in [
        datetime(1970, 1, 1, 1, tzinfo=ahead),
        datetime(1969, 12, 31, 23, tzinfo=behind),
    ]:
        clock.advance(HOUR)
        clock.set(moment)
        assert clock.now() == MIDNIGHT
        assert clock.now().tzinfo is UTC
    clock.advance(HOUR)
    for moment in [
        datetime(1970, 1, 1, 0, 59, tzinfo=ahead),
        MIDNIGHT - MICROSECOND,
        datetime.min.replace(tzinfo=ahead),
    ]:
        with pytest.raises(ValueError):
            clock.set(moment)
    with pytest.raises(ValueError, match="by must not be negative"):
        clock.advance(-MICROSECOND)
    assert clock.now() == MIDNIGHT + HOUR


def test_a_moment_needs_a_time_zone() -> None:
    nowhere: Any = type("Nowhere", (tzinfo,), {"utcoffset": lambda *_: None})
    clock = lp.FakeClock()
    with pytest.raises(TypeError, match="time zone"):
        clock.set(datetime(1970, 1, 2))
    with pytest.raises(TypeError):
        clock.set(datetime(1970, 1, 2, tzinfo=nowhere()))
    assert clock.now() == MIDNIGHT


def test_a_moment_of_a_subclass_is_read_without_its_own_subtraction() -> None:
    class Moment(datetime):
        def __sub__(self, _: object) -> Any:
            return HOUR

    clock = lp.FakeClock()
    clock.set(Moment(1970, 1, 2, tzinfo=UTC))
    assert clock.now() == MIDNIGHT + 24 * HOUR
    with pytest.raises(ValueError, match="before 1970"):
        clock.set(Moment(1969, 1, 1, tzinfo=UTC))


def test_two_boards_share_the_built_in_part_of_a_clock() -> None:
    class Broken(lp.FakeClock):
        def now(self) -> datetime:
            raise AssertionError("the board ran the caller's code")

    clock = Broken()
    boards = [lp.Board.start(clock=clock) for _ in range(2)]
    clock.advance(HOUR)
    for board in boards:
        board.publish("p", "k", rank=1, payload=b"")
        board.publish("p", "k", rank=2, payload=b"")
        assert board.latest == MIDNIGHT + HOUR


def test_discards_of_two_pockets_are_in_the_order_they_were_made() -> None:
    board = lp.Board.start(clock=lp.FakeClock())
    for pocket_key, rank in [("q", 5), ("p", 5), ("q", 4), ("p", 3), ("q", 2), ("p", 6)]:
        board.publish(pocket_key, "k", rank=rank, payload=b"")
    made = [(discard.pocket_key, discard.rank) for discard in board.discards]
    assert made == [("q", 4), ("p", 3), ("q", 2), ("p", 5)]


def test_a_payload_comes_back_whole_and_passes_nothing_on() -> None:
    board = lp.Board.start(clock=lp.FakeClock())
    every_byte = bytes(range(256))
    trace = lp.TraceContext("parent \N{SNOWMAN}", "state")
    board.publish("p", "k", rank=1, payload=every_byte, trace_context=trace)
    board.publish("p", "k", rank=2, payload=b"")
    board.publish("p", "k", rank=3, payload=b"")
    shown = [(discard.payload, discard.trace_context) for discard in board.discards]
    assert shown == [(every_byte, trace), (b"", None)]


NAMES = [
    ("", "k", "the pocket key is empty"),
    ("p", "a/b", "the record key has a '/'"),
    ("p" * 1023, "k", "the record name is longer than 1,024 bytes"),
    ("\ud800", "k", "the pocket key has no UTF-8 form"),
    ("p", "\ud800", "the record key has no UTF-8 form"),
    ("\ud800", "\ud800", "the pocket key has no UTF-8 form"),
    # The fault that decision 0030 puts first is hidden.
    ("", "\ud800", "the record key has no UTF-8 form"),
]


@pytest.mark.parametrize(("pocket_key", "record_key", "text"), NAMES)
def test_the_rank_is_checked_before_the_name(pocket_key: str, record_key: str, text: str) -> None:
    clock = lp.FakeClock()
    board = lp.Board.start(clock=clock)
    board.publish("p", "k", rank=1, payload=b"")
    board.publish("p", "k", rank=2, payload=b"")
    before = (board.latest, board.discards)
    clock.advance(HOUR)
    for rank in (2**63, -(2**63) - 1):
        with pytest.raises(lp.RankOutOfRange):
            board.publish(pocket_key, record_key, rank=rank, payload=b"")
    with pytest.raises(lp.InvalidRecordName) as refused:
        board.publish(pocket_key, record_key, rank=3, payload=b"")
    assert str(refused.value) == text
    assert (board.latest, board.discards) == before


@pytest.mark.parametrize("one", [lp.Board.start(clock=lp.FakeClock()), lp.FakeClock()])
@pytest.mark.parametrize("make_another", [copy.copy, copy.deepcopy, pickle.dumps])
def test_a_board_and_a_clock_cannot_be_copied(one: object, make_another) -> None:
    with pytest.raises(TypeError):
        make_another(one)


def test_a_board_is_made_by_start_alone_and_its_views_are_read_only() -> None:
    with pytest.raises(TypeError):
        lp.Board()
    board = lp.Board.start(clock=lp.FakeClock())
    for view in ("latest", "discards"):
        with pytest.raises(AttributeError):
            setattr(board, view, None)


@pytest.mark.parametrize("value", [lp.TraceContext("parent"), shed_one(None)])
def test_the_values_of_a_board_are_frozen(value: Any) -> None:
    for field in fields(value):
        with pytest.raises(FrozenInstanceError):
            setattr(value, field.name, None)
