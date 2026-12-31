"""Sequences of calls, checked against the rules of the two specifications."""

from dataclasses import dataclass

import pytest
import record_queue as rq
from hypothesis import given
from hypothesis import strategies as st

RANK_MIN, RANK_MAX = -(2**63), 2**63 - 1
KEYS = ["", "a", "\u00e9", "e\u0301", "\ud800"]
RANKS = [RANK_MIN - 1, RANK_MIN, -1, 0, 1, RANK_MAX, RANK_MAX + 1]
LIMITS = [None, -(10**100), 0, 1, 2, 10**100]


@dataclass(frozen=True)
class Publish:
    """A publish. Its payload is the index of the step."""

    key: str
    rank: int


@dataclass(frozen=True)
class Pull:
    limit: int | None


@dataclass(frozen=True)
class PullMore:
    """A pull into the held set that many pulls before the newest, wrapping round."""

    back: int
    limit: int | None


@dataclass(frozen=True)
class Release:
    """A release of a held set, counted in the same way."""

    back: int


@dataclass(frozen=True)
class Ack:
    """An ack of a key in a held set, counted in the same way."""

    back: int
    key: str


@dataclass(frozen=True)
class Nack:
    """A nack. Its note is the index of the step, or `None`."""

    back: int
    key: str
    noted: bool


type Step = Publish | Pull | PullMore | Release | Ack | Nack
type View = tuple[str, int, int, rq.Mark]


@dataclass
class Set:
    """A held set, what it handed out, and its result once it has ended."""

    handle: rq.HeldSet[int]
    records: list[rq.HeldRecord[int]]
    views: list[View]
    result: rq.Ended[int] | None


@dataclass
class Record:
    """A record as the core specification describes it."""

    rank: int
    payload: int
    position: int
    held: tuple[int, int] | None = None
    """The held rank and payload."""
    mark: rq.Mark = rq.Mark.UNSETTLED
    note: int | None = None
    deferred_position: int | None = None


def only_rule(rules: dict[str, bool]) -> str:
    """Return the one rule whose `requires` clauses all hold."""
    [rule] = [rule for rule, holds in rules.items() if holds]
    return rule


def is_utf8(key: str) -> bool:
    return not any("\ud800" <= char <= "\udfff" for char in key)


def view(record: rq.HeldRecord[int]) -> View:
    return record.key, record.rank, record.payload, record.mark


class Model:
    """A queue, and what the rules say it stores."""

    def __init__(self) -> None:
        self.queue: rq.RecordQueue[int] = rq.RecordQueue()
        self.records: dict[str, Record] = {}
        self.next_arrival = 0
        self.sets = [Set(self.queue.pull(), [], [], rq.Ended((), ()))]
        self.freed: list[str] = []
        """The `Freed` rules that fired, in order."""

    def open_set(self) -> Set | None:
        return next((held for held in self.sets if held.result is None), None)

    def set(self, back: int) -> Set:
        """Return the held set that many pulls before the newest."""
        return self.sets[-1 - back % len(self.sets)]

    def in_order(self) -> list[tuple[str, Record]]:
        return sorted(self.records.items(), key=lambda item: (item[1].position, item[0]))

    def publish(self, key: str, rank: int, payload: int) -> str:
        """Publish, check the answer, and return the rule that fired."""
        try:
            answer: object = self.queue.publish(key, rank=rank, payload=payload)
        except UnicodeEncodeError:
            answer = UnicodeEncodeError
        except rq.Refusal as refusal:
            answer = type(refusal), refusal.args
        utf8 = is_utf8(key)
        valid = utf8 and RANK_MIN <= rank <= RANK_MAX
        record = self.records.get(key)
        higher = valid and record is not None and rank > record.rank
        nothing_deferred = (
            record is not None and record.held is not None and record.deferred_position is None
        )
        rule = only_rule(
            {
                "RefusePublishBrokenKey": not utf8,
                "RefusePublishRankOutOfRange": utf8 and not RANK_MIN <= rank <= RANK_MAX,
                "PublishNewKey": valid and record is None,
                "Supersede": higher and not nothing_deferred,
                "DeferBehindHeldVersion": higher and nothing_deferred,
                "DropStalePublish": valid and record is not None and rank < record.rank,
                "RefusePublishEqualRank": valid and record is not None and rank == record.rank,
            }
        )
        # The same rule's `ensures` clauses.
        match rule, record:
            case "RefusePublishBrokenKey", _:
                assert answer is UnicodeEncodeError
                return rule
            case "RefusePublishRankOutOfRange", _:
                assert answer == (rq.RankOutOfRange, (key,))
                return rule
            case "RefusePublishEqualRank", _:
                assert answer == (rq.EqualRank, (key,))
                return rule
            case "PublishNewKey", _:
                self.records[key] = Record(rank, payload, position=self.next_arrival)
                expected = rq.Published(rq.Outcome.NEW_KEY, None)
            case "Supersede", Record():
                shed = rq.Shed(key, record.rank, record.payload, rq.ShedReason.SUPERSEDED, None)
                record.rank, record.payload = rank, payload
                expected = rq.Published(rq.Outcome.SUPERSEDED, shed)
            case "DeferBehindHeldVersion", Record():
                record.rank, record.payload = rank, payload
                record.deferred_position = self.next_arrival
                expected = rq.Published(rq.Outcome.SUPERSEDED, None)
            case _:
                assert rule == "DropStalePublish"
                shed = rq.Shed(key, rank, payload, rq.ShedReason.STALE, None)
                expected = rq.Published(rq.Outcome.STALE, shed)
        assert answer == expected
        self.next_arrival += 1
        return rule

    def pull(self, limit: int | None) -> str:
        """Pull, check the answer, and return the rule that fired."""
        try:
            answer = self.queue.pull(limit)
        except rq.AlreadyHeld as refusal:
            answer = refusal.args
        queued = any(record.held is None for record in self.records.values())
        is_open = self.open_set() is not None
        rule = only_rule(
            {
                "PullOpensHeldSet": not is_open and (limit is None or limit >= 1) and queued,
                "PullFindsNothing": not is_open
                and ((limit is not None and limit < 1) or not queued),
                "RefusePullAlreadyHeld": is_open,
            }
        )
        match rule:
            case "PullOpensHeldSet":
                assert isinstance(answer, rq.HeldSet)
                self.sets.append(Set(answer, list(answer), self.hold(limit), None))
            case "PullFindsNothing":
                assert isinstance(answer, rq.HeldSet)
                self.sets.append(Set(answer, [], [], rq.Ended((), ())))
            case _:
                assert answer == ()
        return rule

    def hold(self, limit: int | None) -> list[View]:
        """Hold the first queued records, and return their views in order."""
        queued = [(key, record) for key, record in self.in_order() if record.held is None]
        views = []
        for key, record in queued if limit is None else queued[: max(limit, 0)]:
            record.held = record.rank, record.payload
            views.append((key, *record.held, rq.Mark.UNSETTLED))
        return views

    def pull_more(self, back: int, limit: int | None) -> str:
        """Pull into a held set, check the answer, and return the rule that fired."""
        held = self.set(back)
        try:
            answer = held.handle.pull(limit)
        except rq.Refusal as refusal:
            answer = type(refusal), refusal.args
        rule = only_rule(
            {"PyPullMore": held.result is None, "RefusePullMoreEnded": held.result is not None}
        )
        if rule == "RefusePullMoreEnded":
            assert answer == (rq.HeldSetEnded, ())
            return rule
        assert isinstance(answer, list)
        assert [view(record) for record in answer] == self.hold(limit)
        # Every held record is in this set, and stands by its position, whichever pull held it.
        records = {record.key: record for record in [*held.records, *answer]}
        held.views = self.held_views()
        held.records = [records[key] for key, *_ in held.views]
        return rule

    def held_views(self) -> list[View]:
        """Return a view of each held record, in order."""
        records = self.in_order()
        return [(key, *record.held, record.mark) for key, record in records if record.held]

    def mark(self, call: str, back: int, key: str, note: int | None = None) -> str:
        """Ack or nack a key, check the answer, and return the rule that fired."""
        held = self.set(back)
        new, other = rq.Mark.ACKED, rq.Mark.NACKED
        try:
            if call == "Ack":
                answer: object = held.handle.ack(key)
            else:
                new, other = other, new
                answer = held.handle.nack(key, note=note)
        except rq.Refusal as refusal:
            answer = type(refusal), refusal.args
        record = self.records.get(key)
        delegated = held.result is None and is_utf8(key)
        # The record's mark, if the core is asked and holds it.
        mark = record.mark if delegated and record is not None and record.held else None
        rule = only_rule(
            {
                f"Refuse{call}Ended": held.result is not None,
                f"Refuse{call}BrokenKey": held.result is None and not is_utf8(key),
                f"{call}MarksRecord": mark is rq.Mark.UNSETTLED,
                f"{call}Repeats": mark is new,
                f"Refuse{call}NotHeld": delegated and mark is None,
                f"Refuse{call}MarkConflict": mark is other,
            }
        )
        if rule == f"{call}MarksRecord" and record is not None:
            record.mark, record.note = new, note
            held.views = self.held_views()
        refusals = {
            f"Refuse{call}Ended": rq.HeldSetEnded,
            f"Refuse{call}BrokenKey": rq.RecordNotHeld,
            f"Refuse{call}NotHeld": rq.RecordNotHeld,
            f"Refuse{call}MarkConflict": rq.MarkConflict,
        }
        assert answer == ((refusals[rule], (key,)) if rule in refusals else None)
        return rule

    def release(self, back: int) -> str:
        """Release a held set, check the answer, and return the rule that fired."""
        held = self.set(back)
        answer = held.handle.release()
        rule = only_rule(
            {
                "ReleaseOpenHeldSet": held.result is None,
                "ReleaseEndedHeldSet": held.result is not None,
            }
        )
        if rule == "ReleaseOpenHeldSet":
            held.result = self.free()
        assert answer == held.result
        return rule

    def free(self) -> rq.Ended[int]:
        """Take the `Freed` rule of each held record, in order, and return what they shed."""
        dead_letters, superseded = [], []
        for key, record in self.in_order():
            if record.held is None:
                continue
            unsettled = record.mark is rq.Mark.UNSETTLED
            acked = record.mark is rq.Mark.ACKED
            nacked = record.mark is rq.Mark.NACKED
            deferred = record.deferred_position is not None
            rule = only_rule(
                {
                    "RequeueUnsettledRecord": unsettled and not deferred,
                    "SupersedeUnsettledHeldVersion": unsettled and deferred,
                    "ConsumeAckedRecord": acked and not deferred,
                    "ConsumeAckedVersionQueueDeferred": acked and deferred,
                    "DeadLetterNackedRecord": nacked and not deferred,
                    "DeadLetterNackedVersionQueueDeferred": nacked and deferred,
                }
            )
            self.freed.append(rule)
            if rule == "SupersedeUnsettledHeldVersion":
                superseded.append(rq.Shed(key, *record.held, rq.ShedReason.SUPERSEDED, None))
            if rule.startswith("DeadLetter"):
                dead_letters.append(rq.Shed(key, *record.held, rq.ShedReason.NACKED, record.note))
            if rule in ("ConsumeAckedRecord", "DeadLetterNackedRecord"):
                del self.records[key]
                continue
            position = record.position
            if rule.endswith("QueueDeferred") and record.deferred_position is not None:
                position = record.deferred_position
            self.records[key] = Record(record.rank, record.payload, position)
        return rq.Ended(tuple(dead_letters), tuple(superseded))

    def check(self) -> None:
        """Check what the queue and every held set so far show."""
        assert len(self.queue) == len(self.records)
        stored = [key for key in KEYS if key in self.records]
        assert [key for key in KEYS if key in self.queue] == stored
        open_set = self.open_set()
        assert self.queue.held is (open_set and open_set.handle)
        for held in self.sets:
            assert [view(record) for record in held.records] == held.views
            is_open = held.result is None
            inside = held.records if is_open else []
            assert (len(held.handle), bool(held.handle)) == (len(inside), is_open)
            assert all(a is b for a, b in zip(held.handle, inside, strict=True))
            if is_open:
                with pytest.raises(rq.HeldSetOpen) as refusal:
                    _ = held.handle.ended
                assert refusal.value.args == ()
            else:
                assert held.handle.ended == held.result

    def check_versions(self) -> None:
        """Check the versions the queue has not shown yet, which changes the queue."""
        if self.open_set() is None:
            shown = [(held.key, held.rank, held.payload) for held in self.queue.pull()]
            assert shown == [(key, record.rank, record.payload) for key, record in self.in_order()]
            return
        # The highest rank supersedes any lower version, and is refused by an equal one.
        for index, key in enumerate(list(self.records), start=1):
            self.publish(key, RANK_MAX, -index)


def run(steps: list[Step]) -> tuple[list[str], list[str]]:
    """Take each step, and check its answer and the queue after it.

    Return the rule that each step fired, and then the `Freed` rules that the releases fired.
    """
    model = Model()
    fired = []
    for payload, step in enumerate(steps):
        match step:
            case Publish(key, rank):
                fired.append(model.publish(key, rank, payload))
            case Pull(limit):
                fired.append(model.pull(limit))
            case PullMore(back, limit):
                fired.append(model.pull_more(back, limit))
            case Release(back):
                fired.append(model.release(back))
            case Ack(back, key):
                fired.append(model.mark("Ack", back, key))
            case Nack(back, key, noted):
                fired.append(model.mark("Nack", back, key, payload if noted else None))
        model.check()
    model.check_versions()
    return fired, model.freed


def test_every_rule_fires() -> None:
    steps: list[tuple[Step, str]] = [
        (Pull(None), "PullFindsNothing"),
        (Publish("a", RANK_MIN), "PublishNewKey"),
        (Publish("a", 0), "Supersede"),
        (Publish("a", -1), "DropStalePublish"),
        (Publish("a", 0), "RefusePublishEqualRank"),
        (Publish("\u00e9", RANK_MAX), "PublishNewKey"),
        (Publish("e\u0301", 0), "PublishNewKey"),
        (Publish("", 0), "PublishNewKey"),
        (Publish("a", RANK_MAX + 1), "RefusePublishRankOutOfRange"),
        (Publish("a", RANK_MIN - 1), "RefusePublishRankOutOfRange"),
        (Publish("\ud800", RANK_MAX + 1), "RefusePublishBrokenKey"),
        (Pull(0), "PullFindsNothing"),
        (Pull(3), "PullOpensHeldSet"),
        (Pull(0), "RefusePullAlreadyHeld"),
        (Publish("a", 0), "RefusePublishEqualRank"),
        (Publish("a", 2), "DeferBehindHeldVersion"),
        (Publish("a", 1), "DropStalePublish"),
        (Publish("a", 2), "RefusePublishEqualRank"),
        (Publish("a", 3), "Supersede"),
        (Publish("", 1), "Supersede"),
        (PullMore(1, None), "RefusePullMoreEnded"),
        (PullMore(0, -1), "PyPullMore"),
        (PullMore(0, 1), "PyPullMore"),
        (Pull(None), "RefusePullAlreadyHeld"),
        (Release(1), "ReleaseEndedHeldSet"),
        (Release(0), "ReleaseOpenHeldSet"),
        (Release(0), "ReleaseEndedHeldSet"),
        (PullMore(0, None), "RefusePullMoreEnded"),
        (Pull(1), "PullOpensHeldSet"),
        (Release(1), "ReleaseEndedHeldSet"),
        (PullMore(1, None), "RefusePullMoreEnded"),
        (PullMore(0, 10**100), "PyPullMore"),
        (PullMore(0, None), "PyPullMore"),
        # Three versions shed at once, and by position they are not in key order.
        (Publish("", 5), "DeferBehindHeldVersion"),
        (Publish("e\u0301", 5), "DeferBehindHeldVersion"),
        (Publish("a", 5), "DeferBehindHeldVersion"),
        (Release(0), "ReleaseOpenHeldSet"),
    ]
    fired, _ = run([step for step, _ in steps])
    assert fired == [rule for _, rule in steps]


def test_every_rule_of_a_mark_and_of_a_held_version_fires() -> None:
    steps: list[tuple[Step, str]] = [
        *((Publish(key, 0), "PublishNewKey") for key in ("e\u0301", "a", "", "\u00e9")),
        (Ack(0, "a"), "RefuseAckEnded"),
        (Nack(0, "\ud800", True), "RefuseNackEnded"),
        (Pull(3), "PullOpensHeldSet"),
        (Ack(0, "\u00e9"), "RefuseAckNotHeld"),
        (Nack(0, "\u00e9", True), "RefuseNackNotHeld"),
        (Ack(0, "\ud800"), "RefuseAckBrokenKey"),
        (Nack(0, "\ud800", True), "RefuseNackBrokenKey"),
        (Ack(0, "a"), "AckMarksRecord"),
        (Ack(0, "a"), "AckRepeats"),
        (Nack(0, "a", True), "RefuseNackMarkConflict"),
        (Nack(0, "e\u0301", True), "NackMarksRecord"),
        (Nack(0, "e\u0301", True), "NackRepeats"),
        (Ack(0, "e\u0301"), "RefuseAckMarkConflict"),
        (PullMore(0, None), "PyPullMore"),
        (Nack(0, "\u00e9", False), "NackMarksRecord"),
        (Nack(0, "\u00e9", True), "NackRepeats"),
        (Release(0), "ReleaseOpenHeldSet"),
        (Ack(0, ""), "RefuseAckEnded"),
        # Again, with a newer version of each key that arrives after the mark.
        *((Publish(key, 0), "PublishNewKey") for key in ("e\u0301", "a")),
        (Pull(None), "PullOpensHeldSet"),
        (Nack(1, "", True), "RefuseNackEnded"),
        (Ack(0, "a"), "AckMarksRecord"),
        (Nack(0, "e\u0301", True), "NackMarksRecord"),
        *((Publish(key, 1), "DeferBehindHeldVersion") for key in ("a", "e\u0301", "")),
        (Publish("e\u0301", 2), "Supersede"),
        (Release(0), "ReleaseOpenHeldSet"),
    ]
    fired, freed = run([step for step, _ in steps])
    assert fired == [rule for _, rule in steps]
    assert freed == [
        "DeadLetterNackedRecord",
        "ConsumeAckedRecord",
        "RequeueUnsettledRecord",
        "DeadLetterNackedRecord",
        "SupersedeUnsettledHeldVersion",
        "DeadLetterNackedVersionQueueDeferred",
        "ConsumeAckedVersionQueueDeferred",
    ]


# The open set, if there is one, is 0 back.
BACKS = st.sampled_from([0, 0, 1, 2])
PUBLISHES = st.builds(Publish, st.sampled_from(KEYS), st.sampled_from(RANKS))
PULLS = st.builds(Pull, st.sampled_from(LIMITS))
PULL_MORES = st.builds(PullMore, BACKS, st.sampled_from(LIMITS))
RELEASES = st.builds(Release, BACKS)
ACKS = st.builds(Ack, BACKS, st.sampled_from(KEYS))
NACKS = st.builds(Nack, BACKS, st.sampled_from(KEYS), st.booleans())
STEPS = st.sampled_from(
    [PUBLISHES] * 6 + [PULLS] * 2 + [PULL_MORES, RELEASES] + [ACKS, NACKS] * 3
).flatmap(lambda steps: steps)


# Shorter sequences seldom end a marked record that a newer version waits behind.
@given(st.lists(STEPS, min_size=40, max_size=48))
def test_any_sequence_follows_the_rules(steps: list[Step]) -> None:
    run(steps)
