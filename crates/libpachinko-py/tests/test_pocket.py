"""What a pocket answers, where it stands afterwards, and the objects it answers with."""

import copy
import inspect
import pickle
from collections.abc import Callable
from dataclasses import FrozenInstanceError, fields
from typing import Any

import libpachinko as lp
import pytest

STATES = ("is_queued", "is_held", "is_idle", "parked")


def create(key: str = "k", *, next_number: int = 0) -> lp.Pocket[str]:
    """Return a pocket with `key` at rank 1."""
    created = lp.Pocket.create(
        "pocket", next_number=next_number, record_key=key, rank=1, payload="first"
    )
    return created.pocket


def state(pocket: lp.Pocket[Any]) -> tuple[str, int | None]:
    """Return the one state that a pocket is in, and its position."""
    [only] = [name for name in STATES if getattr(pocket, name)]
    return only, pocket.position


def test_a_new_pocket_stands_at_the_number_offered() -> None:
    created = lp.Pocket.create(
        "tenant/a",
        next_number=7,
        record_key="k",
        rank=1,
        payload="v",
        rank_memory=lp.RankMemory.EVERY_KEY,
    )
    assert created.used == 2
    pocket = created.pocket
    assert (pocket.key, pocket.position, pocket.is_queued) == ("tenant/a", 7, True)


def test_len_and_in_cover_the_keys_that_have_a_record() -> None:
    pocket = create("k")
    assert len(pocket) == 1 and pocket
    assert "k" in pocket
    for other in ("pocket", "\ud800", 1, None, ["k"]):
        assert other not in pocket


def test_only_create_makes_a_pocket_and_it_is_the_only_one() -> None:
    makers: list[Callable[[Any], object]] = [
        lambda _: lp.Pocket(),
        lambda _: lp.Pocket("pocket"),  # type: ignore
        copy.copy,
        copy.deepcopy,
        pickle.dumps,
    ]
    pocket = create()
    for maker in makers:
        with pytest.raises(TypeError):
            maker(pocket)
    assert (pocket.key, pocket.position, len(pocket)) == ("pocket", 0, 1)


def test_an_answer_is_frozen_and_carries_the_payload_object() -> None:
    payload = object()
    created = lp.Pocket.create("pocket", next_number=0, record_key="k", rank=1, payload=payload)
    published = created.pocket.publish("k", rank=2, next_number=2, payload=object())
    shed = published.shed
    assert shed is not None and shed.payload is payload
    [held] = created.pocket.pull(1)
    ended = created.pocket.end_hold(lp.Place.KEEP)
    answers = [
        (created, "used"),
        (published, "used"),
        (shed, "rank"),
        (held, "rank"),
        (ended, "fate"),
    ]
    for answer, field in answers:
        with pytest.raises(FrozenInstanceError):
            setattr(answer, field, 3)


@pytest.mark.parametrize(
    "name", ["key", "position", *STATES, "remembered_key_count", "held_records"]
)
def test_a_property_is_read_only(name: str) -> None:
    with pytest.raises(AttributeError):
        setattr(create(), name, None)


def test_the_exceptions_form_the_tree_of_the_specification() -> None:
    assert lp.LibpachinkoError.__bases__ == (Exception,)
    assert lp.Refusal.__bases__ == (lp.LibpachinkoError,)
    for refusal in (
        lp.RankOutOfRange,
        lp.NumberOutOfRange,
        lp.PocketNotClaimable,
        lp.NotHeld,
        lp.EqualRank,
        lp.RecordNotHeld,
        lp.MarkConflict,
        lp.ConfigRefused,
        lp.InvalidRecordName,
    ):
        assert refusal.__bases__ == (lp.Refusal,)


def test_the_package_has_the_names_of_the_specification() -> None:
    classes = "Pocket PocketCreated PocketPublished HoldEnded Shed HeldView"
    of_a_board = "Board FakeClock TraceContext Discard ConfigBound ConfigRefused InvalidRecordName"
    enum_names = "Outcome ShedReason Mark RankMemory Place PocketFate"
    refusals = "RankOutOfRange NumberOutOfRange PocketNotClaimable NotHeld EqualRank RecordNotHeld"
    others = "version LibpachinkoError Refusal MarkConflict"
    assert sorted(lp.__all__) == sorted(
        f"{classes} {of_a_board} {enum_names} {refusals} {others}".split()
    )
    enums = {
        lp.Outcome: ["CREATED", "NEW_KEY", "SUPERSEDED", "STALE"],
        lp.ShedReason: ["SUPERSEDED", "STALE", "NACKED"],
        lp.Mark: ["UNSETTLED", "ACKED", "NACKED"],
        lp.RankMemory: ["EVERY_KEY"],
        lp.Place: ["KEEP", "MOVE", "PARK"],
        lp.PocketFate: ["QUEUED", "IDLE", "PARKED"],
        lp.ConfigBound: [
            "EXPIRY_LIMIT_POSITIVE",
            "PULL_BATCH_POSITIVE",
            "LEASE_TTL_NON_NEGATIVE",
            "DISCARD_TTL_NON_NEGATIVE",
            "DEAD_LETTER_TTL_NON_NEGATIVE",
        ],
    }
    for enum, names in enums.items():
        assert [member.name for member in enum] == names
    answers: dict[type[Any], str] = {
        lp.PocketCreated: "pocket used",
        lp.PocketPublished: "outcome shed revived used",
        lp.HoldEnded: "fate shed",
        lp.Shed: "key rank payload reason note",
        lp.HeldView: "key rank payload mark",
        lp.TraceContext: "traceparent tracestate",
        lp.Discard: "pocket_key record_key rank payload trace_context reason shed_at expires_at",
    }
    for answer, names in answers.items():
        assert [field.name for field in fields(answer)] == names.split()
    required, keyword = inspect.Parameter.POSITIONAL_OR_KEYWORD, inspect.Parameter.KEYWORD_ONLY
    settings = [
        "lease_ttl",
        "max_consecutive_expiries",
        "max_pull_batch",
        "discard_ttl",
        "dead_letter_ttl",
    ]
    signatures: dict[Callable[..., object], tuple[list[str], list[str], dict[str, None]]] = {
        lp.Pocket.create: (
            ["key"],
            ["next_number", "record_key", "rank", "payload", "rank_memory"],
            {"rank_memory": None},
        ),
        lp.Pocket.publish: (["self", "record_key"], ["rank", "next_number", "payload"], {}),
        lp.Pocket.pull: (["self", "limit"], [], {}),
        lp.Pocket.ack: (["self", "record_key"], [], {}),
        lp.Pocket.nack: (["self", "record_key"], ["note"], {"note": None}),
        lp.Pocket.end_hold: (["self", "place"], ["position"], {"position": None}),
        lp.Board.start: ([], ["clock", *settings], dict.fromkeys(settings)),
        lp.Board.publish: (
            ["self", "pocket_key", "record_key"],
            ["rank", "payload", "trace_context"],
            {"trace_context": None},
        ),
        lp.FakeClock.advance: (["self", "by"], [], {}),
        lp.FakeClock.set: (["self", "moment"], [], {}),
    }
    for call, (positional, keywords, defaults) in signatures.items():
        parameters = inspect.signature(call).parameters.values()
        assert [(p.name, p.kind) for p in parameters] == [
            *((name, required) for name in positional),
            *((name, keyword) for name in keywords),
        ]
        given = {p.name: p.default for p in parameters if p.default is not inspect.Parameter.empty}
        assert given == defaults


@pytest.mark.parametrize("acked", [False, True])
@pytest.mark.parametrize("place", lp.Place)
def test_the_end_of_a_hold_places_the_pocket(place: lp.Place, acked: bool) -> None:
    pocket = create()
    assert state(pocket) == ("is_queued", 0)
    assert pocket.pull(0) == [] and state(pocket) == ("is_queued", 0)
    pocket.pull(1)
    assert state(pocket) == ("is_held", 0)
    if acked:
        pocket.ack("k")
    ended = pocket.end_hold(place, position=5 if place is lp.Place.MOVE else None)
    fate, expected = {
        (lp.Place.KEEP, False): (lp.PocketFate.QUEUED, ("is_queued", 0)),
        (lp.Place.MOVE, False): (lp.PocketFate.QUEUED, ("is_queued", 5)),
        (lp.Place.PARK, False): (lp.PocketFate.PARKED, ("parked", None)),
        (lp.Place.KEEP, True): (lp.PocketFate.IDLE, ("is_idle", None)),
        (lp.Place.MOVE, True): (lp.PocketFate.IDLE, ("is_idle", None)),
        (lp.Place.PARK, True): (lp.PocketFate.PARKED, ("parked", None)),
    }[place, acked]
    assert ended == lp.HoldEnded(fate, ())
    assert state(pocket) == expected
    assert bool(pocket) is not acked
    # Out of line, nothing can be pulled, and without a hold nothing can be marked or ended.
    if pocket.position is None:
        with pytest.raises(lp.PocketNotClaimable):
            pocket.pull(0)
    for call in (
        lambda: pocket.ack("k"),
        lambda: pocket.nack("k"),
        lambda: pocket.end_hold(lp.Place.KEEP),
    ):
        with pytest.raises(lp.NotHeld):
            call()
    assert state(pocket) == expected


def parked_with_two() -> lp.Pocket[str]:
    """Return a parked pocket with "k1" at 4 and "k2" at 5. The next number is 6."""
    pocket = create("k1", next_number=3)
    pocket.publish("k2", rank=1, next_number=5, payload="second")
    pocket.pull(1)
    pocket.end_hold(lp.Place.PARK)
    assert state(pocket) == ("parked", None) and len(pocket) == 2
    return pocket


def test_a_new_record_joins_those_that_wait_in_a_parked_pocket() -> None:
    pocket = parked_with_two()
    published = pocket.publish("k3", rank=1, next_number=6, payload="third")
    assert published == lp.PocketPublished(lp.Outcome.NEW_KEY, None, True, 2)
    assert state(pocket) == ("is_queued", 7)
    assert [record.key for record in pocket.pull(3)] == ["k1", "k2", "k3"]


def test_a_record_superseded_in_a_parked_pocket_keeps_its_place() -> None:
    pocket = parked_with_two()
    published = pocket.publish("k1", rank=2, next_number=6, payload="newer")
    shed = lp.Shed("k1", 1, "first", lp.ShedReason.SUPERSEDED, None)
    assert published == lp.PocketPublished(lp.Outcome.SUPERSEDED, shed, True, 1)
    assert state(pocket) == ("is_queued", 6)
    assert [record.key for record in pocket.pull(2)] == ["k1", "k2"]
