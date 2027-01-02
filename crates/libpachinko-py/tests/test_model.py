"""Sequences of calls, checked against the rules of the three specifications."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import libpachinko as lp
from hypothesis import given
from hypothesis import strategies as st

MIN, MAX = -(2**63), 2**63 - 1
KEYS = ["a", "b", "c", "\ud800"]
RANKS = [MIN - 1, MIN, *range(6), MAX, MAX + 1]
OUT_OF_RANGE = {"too_small": MIN - 1, "too_big": MAX + 1}
LIMITS = [-(10**100), 0, 1, 2, 10**100]


@dataclass(frozen=True)
class Publish:
    """A publish. Its payload is the index of the step.

    `number` is "next", "last", "too_small" or "too_big". The last number is offered only out of
    line: in line, a pocket would take it, and no number would be left for the steps that follow.
    """

    key: str
    rank: int
    number: str = "next"


@dataclass(frozen=True)
class Pull:
    limit: int


@dataclass(frozen=True)
class Ack:
    key: str


@dataclass(frozen=True)
class Nack:
    """A nack. Its note is the index of the step, or `None`."""

    key: str
    noted: bool = True


@dataclass(frozen=True)
class EndHold:
    """The end of a hold, with the position "none", "next", "too_small" or "too_big"."""

    place: lp.Place
    position: str = "none"


type Step = Publish | Pull | Ack | Nack | EndHold


@dataclass
class Record:
    """A record as the core specification describes it."""

    rank: int
    payload: int
    position: int
    held: tuple[int, int] | None = None
    """The held rank and payload."""
    mark: lp.Mark = lp.Mark.UNSETTLED
    note: int | None = None
    deferred_position: int | None = None


def is_utf8(key: str) -> bool:
    return not any("\ud800" <= char <= "\udfff" for char in key)


def is_signed_64_bit(number: int) -> bool:
    return MIN <= number <= MAX


def answer(call: Callable[[], object]) -> object:
    """Return what the call answers, or the type of the exception that it raises."""
    try:
        return call()
    except (lp.LibpachinkoError, TypeError, UnicodeEncodeError) as error:
        return type(error)


class Model:
    """A pocket, and what the rules say it stores. It starts with "a" at rank 1."""

    def __init__(self) -> None:
        created = lp.Pocket.create("pocket", next_number=0, record_key="a", rank=1, payload=-1)
        self.pocket = created.pocket
        assert created == lp.PocketCreated(self.pocket, 2)
        self.position: int | None = 0
        self.parked = False
        self.records = {"a": Record(rank=1, payload=-1, position=1)}
        self.remembered: dict[str, int] = {}
        self.next_number = 2
        self.fired: set[str] = set()

    def fire(self, rules: dict[str, bool]) -> str:
        """Return the one rule whose `requires` clauses all hold."""
        [rule] = [rule for rule, holds in rules.items() if holds]
        self.fired.add(rule)
        return rule

    def held(self) -> list[tuple[str, Record]]:
        """Return the held records, oldest first."""
        held = [(key, record) for key, record in self.records.items() if record.held]
        return sorted(held, key=lambda item: (item[1].position, item[0]))

    def publish(self, step: Publish, payload: int) -> None:
        in_line = self.position is not None
        last = step.number == "last" and not in_line
        number = MAX if last else OUT_OF_RANGE.get(step.number, self.next_number)
        actual = answer(
            lambda: self.pocket.publish(
                step.key, rank=step.rank, next_number=number, payload=payload
            )
        )
        utf8, rank_fits = is_utf8(step.key), is_signed_64_bit(step.rank)
        number_fits = is_signed_64_bit(number)
        refusals: dict[str, type[Exception]] = {
            "RefusePublishBrokenKey": UnicodeEncodeError,
            "RefusePublishRankOutOfRange": lp.RankOutOfRange,
            "RefusePublishNumberOutOfRange, in Python": lp.NumberOutOfRange,
            "RefusePublishNumberOutOfRange": lp.NumberOutOfRange,
            "PublishRefusedByRecordQueue": lp.EqualRank,
        }
        rule = self.fire(
            {
                "PyPublish": utf8 and rank_fits and number_fits,
                "RefusePublishBrokenKey": not utf8,
                "RefusePublishRankOutOfRange": utf8 and not rank_fits,
                "RefusePublishNumberOutOfRange, in Python": (
                    utf8 and rank_fits and not number_fits
                ),
            }
        )
        if rule == "PyPublish":
            record = self.records.get(step.key)
            newest = record.rank if record else self.remembered.get(step.key)
            refused = step.rank == newest
            stale = newest is not None and step.rank < newest
            rule = self.fire(
                {
                    "PublishKeepsPlace": not refused and (in_line or (not last and stale)),
                    "PublishRevivesPocket": (
                        not in_line and not last and not refused and not stale
                    ),
                    "RefusePublishNumberOutOfRange": not in_line and last,
                    "PublishRefusedByRecordQueue": (in_line or not last) and refused,
                }
            )
        if rule in refusals:
            assert actual is refusals[rule]
            return
        outcome, shed = self.publish_record(step.key, step.rank, number, payload)
        # The table of pocket.allium.
        takes_number = outcome is lp.Outcome.NEW_KEY or (
            outcome is lp.Outcome.SUPERSEDED and shed is None
        )
        revived = rule == "PublishRevivesPocket"
        used = takes_number + revived
        assert actual == lp.PocketPublished(outcome, shed, revived, used)
        if revived:
            self.position = number + takes_number
            self.parked = False
        self.next_number += used

    def publish_record(
        self, key: str, rank: int, number: int, payload: int
    ) -> tuple[lp.Outcome, lp.Shed[int] | None]:
        """Publish as the record queue does, unless it refuses."""
        record = self.records.get(key)
        newest = record.rank if record else self.remembered.get(key, MIN - 1)
        if rank < newest:
            return lp.Outcome.STALE, lp.Shed(key, rank, payload, lp.ShedReason.STALE, None)
        if record is None:
            self.records[key] = Record(rank, payload, number)
            return lp.Outcome.NEW_KEY, None
        replaced = lp.Shed(key, record.rank, record.payload, lp.ShedReason.SUPERSEDED, None)
        record.rank, record.payload = rank, payload
        if record.held and record.deferred_position is None:
            record.deferred_position = number
            return lp.Outcome.SUPERSEDED, None
        return lp.Outcome.SUPERSEDED, replaced

    def pull(self, limit: int) -> None:
        actual = answer(lambda: self.pocket.pull(limit))
        rule = self.fire(
            {
                "PullOpensHold": not self.parked and not self.held() and bool(self.records),
                "PullAddsToHold": bool(self.held()),
                "RefusePullNotClaimable": self.parked or not self.records,
            }
        )
        if rule == "RefusePullNotClaimable":
            assert actual is lp.PocketNotClaimable
            return
        queued = [(key, record) for key, record in self.records.items() if not record.held]
        queued.sort(key=lambda item: (item[1].position, item[0]))
        batch = queued[: max(limit, 0)]
        for _, record in batch:
            record.held = record.rank, record.payload
        assert actual == [
            lp.HeldView(key, record.rank, record.payload, lp.Mark.UNSETTLED)
            for key, record in batch
        ]

    def mark(self, name: str, key: str, mark: lp.Mark, note: int | None) -> None:
        pocket = self.pocket
        actual = answer(
            lambda: pocket.ack(key) if mark is lp.Mark.ACKED else pocket.nack(key, note=note)
        )
        held, utf8 = bool(self.held()), is_utf8(key)
        rule = self.fire(
            {f"Py{name}": not held or utf8, f"Refuse{name}BrokenKey": held and not utf8}
        )
        if rule == f"Py{name}":
            rule = self.fire({f"{name}HeldRecord": held, f"Refuse{name}WithoutHold": not held})
        if rule == f"Refuse{name}WithoutHold":
            assert actual is lp.NotHeld
            return
        record = self.records.get(key)
        if record is None or record.held is None:
            assert actual is lp.RecordNotHeld
        elif record.mark not in (lp.Mark.UNSETTLED, mark):
            assert actual is lp.MarkConflict
        else:
            assert actual is None
            if record.mark is lp.Mark.UNSETTLED:
                record.mark, record.note = mark, note

    def end_hold(self, step: EndHold) -> None:
        place = step.place
        position = {"none": None, "next": self.next_number, **OUT_OF_RANGE}[step.position]
        actual = answer(lambda: self.pocket.end_hold(place, position=position))
        moves, given = place is lp.Place.MOVE, position is not None
        fits = position is not None and is_signed_64_bit(position)
        refusals: dict[str, type[Exception]] = {
            "RefuseEndHoldWrongShape": TypeError,
            "RefuseEndHoldNumberOutOfRange": lp.NumberOutOfRange,
            "RefuseEndHoldWithoutHold": lp.NotHeld,
        }
        rule = self.fire(
            {
                "PyEndHold": (moves and fits) or (not moves and not given),
                "RefuseEndHoldWrongShape": (moves and not given) or (not moves and given),
                "RefuseEndHoldNumberOutOfRange": moves and given and not fits,
            }
        )
        if rule == "PyEndHold":
            held = self.held()
            ending = [
                key
                for key, record in held
                if record.mark is not lp.Mark.UNSETTLED and record.deferred_position is None
            ]
            left = len(self.records) > len(ending)
            keeps, parks = place is lp.Place.KEEP, place is lp.Place.PARK
            rule = self.fire(
                {
                    "EndHoldKeepsPlace": bool(held) and keeps and left,
                    "EndHoldMovesPocket": bool(held) and moves and left,
                    "EndHoldIdlesEmptyPocket": bool(held) and not parks and not left,
                    "EndHoldParksPocket": bool(held) and parks,
                    "RefuseEndHoldWithoutHold": not held,
                }
            )
        if rule in refusals:
            assert actual is refusals[rule]
            return
        fate, self.position = {
            "EndHoldKeepsPlace": (lp.PocketFate.QUEUED, self.position),
            "EndHoldMovesPocket": (lp.PocketFate.QUEUED, position),
            "EndHoldIdlesEmptyPocket": (lp.PocketFate.IDLE, None),
            "EndHoldParksPocket": (lp.PocketFate.PARKED, None),
        }[rule]
        self.parked = fate is lp.PocketFate.PARKED
        self.next_number += rule == "EndHoldMovesPocket"
        assert actual == lp.HoldEnded(fate, tuple(self.free_held_records()))

    def free_held_records(self) -> list[lp.Shed[int]]:
        """End the hold as the record queue does, and return what it sheds."""
        shed = []
        for key, record in self.held():
            assert record.held is not None
            rank, payload = record.held
            marked, newer = record.mark is not lp.Mark.UNSETTLED, record.deferred_position
            if record.mark is lp.Mark.NACKED:
                shed.append(lp.Shed(key, rank, payload, lp.ShedReason.NACKED, record.note))
            elif not marked and newer is not None:
                shed.append(lp.Shed(key, rank, payload, lp.ShedReason.SUPERSEDED, None))
            if marked and newer is None:
                del self.records[key]
                self.remembered[key] = rank
                continue
            place = newer if marked and newer is not None else record.position
            self.records[key] = Record(record.rank, record.payload, place)
        return shed

    def take(self, step: Step, index: int) -> None:
        """Take one step, and check its answer and the pocket after it."""
        match step:
            case Publish():
                self.publish(step, index)
            case Pull(limit):
                self.pull(limit)
            case Ack(key):
                self.mark("Ack", key, lp.Mark.ACKED, None)
            case Nack(key, noted):
                self.mark("Nack", key, lp.Mark.NACKED, index if noted else None)
            case EndHold():
                self.end_hold(step)
        self.check()

    def check(self) -> None:
        """Check everything the pocket shows."""
        pocket, held = self.pocket, bool(self.held())
        assert (pocket.key, pocket.position) == ("pocket", self.position)
        assert (pocket.is_queued, pocket.is_held, pocket.is_idle, pocket.parked) == (
            not self.parked and not held and bool(self.records),
            held,
            not self.parked and not self.records,
            self.parked,
        )
        assert pocket.remembered_key_count == len(self.remembered)
        assert pocket.held_records == tuple(
            lp.HeldView(key, *record.held, record.mark)
            for key, record in self.held()
            if record.held is not None
        )
        assert len(pocket) == len(self.records) and bool(pocket) is bool(self.records)
        others: list[Any] = [1, None, "pocket"]
        for key in [*KEYS, *others]:
            assert (key in pocket) is (key in self.records)


def run(steps: list[Step]) -> set[str]:
    """Take each step, and return the rules that fired."""
    model = Model()
    for index, step in enumerate(steps):
        model.take(step, index)
    fired = set(model.fired)
    # The last two show the order of every record, and so the numbers that they were given.
    for step in (Publish("drain", 1), EndHold(lp.Place.KEEP), Pull(10)):
        model.take(step, len(steps))
    return fired


RULES = {
    "PyPublish",
    "RefusePublishBrokenKey",
    "RefusePublishRankOutOfRange",
    "RefusePublishNumberOutOfRange, in Python",
    "PublishKeepsPlace",
    "PublishRevivesPocket",
    "RefusePublishNumberOutOfRange",
    "PublishRefusedByRecordQueue",
    "PullOpensHold",
    "PullAddsToHold",
    "RefusePullNotClaimable",
    "PyAck",
    "RefuseAckBrokenKey",
    "AckHeldRecord",
    "RefuseAckWithoutHold",
    "PyNack",
    "RefuseNackBrokenKey",
    "NackHeldRecord",
    "RefuseNackWithoutHold",
    "PyEndHold",
    "RefuseEndHoldWrongShape",
    "RefuseEndHoldNumberOutOfRange",
    "EndHoldKeepsPlace",
    "EndHoldMovesPocket",
    "EndHoldIdlesEmptyPocket",
    "EndHoldParksPocket",
    "RefuseEndHoldWithoutHold",
}


def test_every_rule_fires() -> None:
    keep, move, park = lp.Place
    fired = run(
        [
            Publish("\ud800", MAX + 1, "too_big"),
            Publish("\ud800", 1, "too_big"),
            Publish("a", MAX + 1, "too_big"),
            Publish("a", 1, "too_big"),
            Publish("a", 1, "too_small"),
            Publish("a", 1),
            Publish("b", 1),
            Ack("\ud800"),
            Nack("\ud800"),
            EndHold(move),
            EndHold(keep, "too_big"),
            EndHold(move, "too_big"),
            EndHold(move, "too_small"),
            EndHold(move, "next"),
            Pull(1),
            Pull(1),
            Ack("\ud800"),
            Nack("\ud800"),
            Ack("a"),
            Nack("b"),
            Publish("b", 2),
            EndHold(move, "next"),
            Pull(1),
            EndHold(keep),
            Pull(1),
            Ack("b"),
            EndHold(keep),
            # Out of line. The last number is refused before the equal rank.
            Publish("b", 3, "last"),
            Publish("b", 2, "last"),
            Pull(10**100),
            Publish("b", 3),
            Pull(1),
            EndHold(park),
        ]
    )
    assert fired == RULES


keys = st.sampled_from(KEYS)
ends = st.sampled_from(
    [EndHold(lp.Place.KEEP), EndHold(lp.Place.MOVE, "next"), EndHold(lp.Place.PARK)]
)
steps = st.one_of(
    st.builds(Publish, keys, st.sampled_from(RANKS)),
    st.builds(
        Publish, keys, st.sampled_from(RANKS), st.sampled_from(["last", "last", *OUT_OF_RANGE])
    ),
    st.builds(Pull, st.sampled_from(LIMITS)),
    st.builds(Ack, keys),
    st.builds(Nack, keys, st.booleans()),
    ends,
    st.builds(EndHold, st.sampled_from(lp.Place), st.sampled_from(["none", "next", *OUT_OF_RANGE])),
)
# Single steps seldom happen in a hold, and seldom empty a pocket. So some parts of a sequence open
# a hold first, and some take out every record.
single = steps.map(lambda step: [step])
holding = st.tuples(steps, steps).map(lambda pair: [Pull(10), *pair])
emptying = ends.map(lambda end: [Pull(10), Ack("a"), Ack("b"), Ack("c"), end])
sequences = st.lists(st.one_of(single, holding, emptying), min_size=10, max_size=40)


def test_any_sequence_follows_the_rules() -> None:
    fired: set[str] = set()

    @given(sequences)
    def follow(parts: list[list[Step]]) -> None:
        fired.update(run([step for part in parts for step in part]))

    follow()
    assert fired == RULES
