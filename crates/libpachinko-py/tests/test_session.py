"""Longer sequences of calls, each with every answer written out."""

from datetime import UTC, datetime, timedelta

import libpachinko as lp
import pytest


def test_the_canonical_session() -> None:
    n = 0
    created = lp.Pocket.create("tenant/a", next_number=n, record_key="k1", rank=1, payload="v1")
    p = created.pocket
    assert created.used == 2
    n += created.used
    assert (p.key, p.position, p.parked, p.is_queued, p.is_held, p.is_idle) == (
        "tenant/a",
        0,
        False,
        True,
        False,
        False,
    )
    assert len(p) == 1 and "k1" in p and p.remembered_key_count == 0

    batch = p.pull(1)
    assert p.is_held and batch == [lp.HeldView("k1", 1, "v1", lp.Mark.UNSETTLED)]
    deferred = p.publish("k1", rank=2, next_number=n, payload="v2")
    assert deferred == lp.PocketPublished(lp.Outcome.SUPERSEDED, None, False, 1)
    n += deferred.used  # n is now 3
    p.nack("k1", note="bad")
    moved = p.end_hold(lp.Place.MOVE, position=n)
    assert moved == lp.HoldEnded(
        lp.PocketFate.QUEUED, (lp.Shed("k1", 1, "v1", lp.ShedReason.NACKED, "bad"),)
    )
    assert p.is_queued and p.position == 3
    n += 1  # n is now 4

    p.pull(1)
    p.ack("k1")
    idled = p.end_hold(lp.Place.MOVE, position=n)  # 4 is unused because no record stays
    assert idled == lp.HoldEnded(lp.PocketFate.IDLE, ())
    assert p.is_idle and p.position is None and p.remembered_key_count == 1

    stale = p.publish("k1", rank=1, next_number=n, payload="old")  # reuses 4; spends 0
    assert stale == lp.PocketPublished(
        lp.Outcome.STALE, lp.Shed("k1", 1, "old", lp.ShedReason.STALE, None), False, 0
    )
    assert p.is_idle and p.position is None
    with pytest.raises(lp.EqualRank):
        p.publish("k1", rank=2, next_number=n, payload="dup")
    assert p.is_idle and p.position is None and len(p) == 0

    revived = p.publish("k1", rank=3, next_number=n, payload="v3")  # record 4, pocket 5
    assert revived == lp.PocketPublished(lp.Outcome.NEW_KEY, None, True, 2)
    n += revived.used  # n is now 6
    assert p.is_queued and p.position == 5

    p.pull(1)
    parked = p.end_hold(lp.Place.PARK)
    assert parked == lp.HoldEnded(lp.PocketFate.PARKED, ())
    assert p.parked and p.position is None and "k1" in p
    with pytest.raises(lp.PocketNotClaimable):
        p.pull(1)
    assert p.parked and p.position is None

    sup_rev = p.publish(
        "k1", rank=4, next_number=n, payload="v4"
    )  # waiting record keeps 4, pocket 6
    assert sup_rev == lp.PocketPublished(
        lp.Outcome.SUPERSEDED, lp.Shed("k1", 3, "v3", lp.ShedReason.SUPERSEDED, None), True, 1
    )
    n += sup_rev.used  # n is now 7
    assert p.is_queued and p.position == 6


def test_three_records_pulled_in_two_calls_keep_their_order() -> None:
    created = lp.Pocket.create("pocket", next_number=0, record_key="b", rank=1, payload="b1")
    p = created.pocket
    p.publish("a", rank=1, next_number=2, payload="a1")
    p.publish("c", rank=1, next_number=3, payload="c1")

    b, a = p.pull(2)
    assert (b.key, a.key) == ("b", "a")
    waiting = p.publish("b", rank=2, next_number=4, payload="b2")
    assert waiting == lp.PocketPublished(lp.Outcome.SUPERSEDED, None, False, 1)
    p.nack("a", note="bad")
    [c] = p.pull(5)
    assert c.key == "c"
    p.ack("c")
    assert p.held_records == (
        lp.HeldView("b", 1, "b1", lp.Mark.UNSETTLED),
        lp.HeldView("a", 1, "a1", lp.Mark.NACKED),
        lp.HeldView("c", 1, "c1", lp.Mark.ACKED),
    )
    assert p.end_hold(lp.Place.KEEP) == lp.HoldEnded(
        lp.PocketFate.QUEUED,
        (
            lp.Shed("b", 1, "b1", lp.ShedReason.SUPERSEDED, None),
            lp.Shed("a", 1, "a1", lp.ShedReason.NACKED, "bad"),
        ),
    )
    assert p.pull(5) == [lp.HeldView("b", 2, "b2", lp.Mark.UNSETTLED)]


def test_the_canonical_session_of_a_board() -> None:
    hour = timedelta(hours=1)
    clock = lp.FakeClock()  # stands still until you move it; starts at 1970-01-01 00:00 UTC
    with pytest.raises(lp.ConfigRefused) as refused:
        lp.Board.start(clock=clock, max_pull_batch=0, discard_ttl=-hour)
    bounds = lp.ConfigBound
    assert refused.value.broken_bounds == (
        bounds.PULL_BATCH_POSITIVE,
        bounds.DISCARD_TTL_NON_NEGATIVE,
    )
    board = lp.Board.start(clock=clock, discard_ttl=2 * hour)

    # A pocket key and a record key name a record. Publishing makes the pocket.
    assert board.publish("tenant/a", "k1", rank=2, payload=b"v2") is lp.Outcome.CREATED
    clock.advance(hour)
    assert board.publish("tenant/a", "k2", rank=1, payload=b"other") is lp.Outcome.NEW_KEY
    midnight = datetime(1970, 1, 1, tzinfo=UTC)
    assert board.latest == midnight  # only a publish that sheds a version moves the board's time

    # The highest rank wins. The version that loses is kept as a discard.
    trace = lp.TraceContext("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01")
    outcome = board.publish("tenant/a", "k1", rank=5, payload=b"v5", trace_context=trace)
    assert outcome is lp.Outcome.SUPERSEDED
    one = midnight + hour
    assert board.latest == one
    assert board.discards == (
        lp.Discard("tenant/a", "k1", 2, b"v2", None, lp.ShedReason.SUPERSEDED, one, one + 2 * hour),
    )

    # The clock goes back. The board's time does not.
    clock.set(midnight)
    assert board.publish("tenant/a", "k1", rank=1, payload=b"v1") is lp.Outcome.STALE
    assert clock.now() == midnight and board.latest == one
    clock.set(midnight + 5 * hour)
    assert board.publish("tenant/a", "k1", rank=6, payload=b"v6") is lp.Outcome.SUPERSEDED
    assert [(d.rank, d.reason.value, d.shed_at.hour) for d in board.discards] == [
        (2, "superseded", 1),
        (1, "stale", 1),
        (5, "superseded", 5),  # in the order they were made
    ]
    assert board.discards[2].trace_context == trace  # it stays with its version

    # A refused publish changes nothing. The rank is checked before the name.
    clock.advance(hour)
    before = (board.latest, board.discards)
    with pytest.raises(lp.EqualRank):
        board.publish("tenant/a", "k1", rank=6, payload=b"again")
    with pytest.raises(lp.RankOutOfRange):
        board.publish("tenant//a", "k1", rank=2**63, payload=b"v7")
    with pytest.raises(lp.InvalidRecordName):
        board.publish("tenant//a", "k1", rank=7, payload=b"v7")
    assert (board.latest, board.discards) == before
