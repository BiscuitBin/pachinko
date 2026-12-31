"""Sequences of calls, checked against the rules of the two specifications."""

from dataclasses import dataclass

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


@dataclass
class Record:
    """A record as the core specification describes it."""

    rank: int
    payload: int
    position: int
    held: tuple[int, int] | None = None
    """The held rank and payload."""
    deferred: bool = False


def only_rule(rules: dict[str, bool]) -> str:
    """Return the one rule whose `requires` clauses all hold."""
    [rule] = [rule for rule, holds in rules.items() if holds]
    return rule


class Model:
    """A queue, and what the rules say it stores."""

    def __init__(self) -> None:
        self.queue: rq.RecordQueue[int] = rq.RecordQueue()
        self.records: dict[str, Record] = {}
        self.next_arrival = 0
        self.held: rq.HeldSet[int] | None = None
        self.held_records: list[rq.HeldRecord[int]] = []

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
        utf8 = not any("\ud800" <= char <= "\udfff" for char in key)
        valid = utf8 and RANK_MIN <= rank <= RANK_MAX
        record = self.records.get(key)
        higher = valid and record is not None and rank > record.rank
        nothing_deferred = record is not None and record.held is not None and not record.deferred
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
                record.rank, record.payload, record.deferred = rank, payload, True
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
        queued = [record for _, record in self.in_order() if record.held is None]
        rule = only_rule(
            {
                "PullOpensHeldSet": self.held is None
                and (limit is None or limit >= 1)
                and len(queued) > 0,
                "PullFindsNothing": self.held is None
                and ((limit is not None and limit < 1) or len(queued) == 0),
                "RefusePullAlreadyHeld": self.held is not None,
            }
        )
        match rule:
            case "PullOpensHeldSet":
                assert isinstance(answer, rq.HeldSet)
                self.held, self.held_records = answer, list(answer)
                for record in queued[:limit]:
                    record.held = record.rank, record.payload
            case "PullFindsNothing":
                assert isinstance(answer, rq.HeldSet)
                assert (len(answer), bool(answer), list(answer)) == (0, False, [])
            case _:
                assert answer == ()
        return rule

    def check(self) -> None:
        """Check what the queue and its open held set show."""
        assert len(self.queue) == len(self.records)
        stored = [key for key in KEYS if key in self.records]
        assert [key for key in KEYS if key in self.queue] == stored
        assert self.queue.held is self.held
        expected = [
            (key, *record.held, rq.Mark.UNSETTLED)
            for key, record in self.in_order()
            if record.held is not None
        ]
        shown = [(held.key, held.rank, held.payload, held.mark) for held in self.held_records]
        assert shown == expected
        if self.held is not None:
            assert (len(self.held), bool(self.held)) == (len(expected), True)
            assert all(a is b for a, b in zip(self.held, self.held_records, strict=True))

    def check_versions(self) -> None:
        """Check the versions the queue has not shown yet, which changes the queue."""
        if self.held is None:
            shown = [(held.key, held.rank, held.payload) for held in self.queue.pull()]
            assert shown == [(key, record.rank, record.payload) for key, record in self.in_order()]
            return
        # The highest rank supersedes any lower version, and is refused by an equal one.
        for key in list(self.records):
            self.publish(key, RANK_MAX, -1)


def run(steps: list[Publish | Pull]) -> list[str]:
    """Take each step, check its answer and the queue after it, and return the rules that fired."""
    model = Model()
    fired = []
    for payload, step in enumerate(steps):
        match step:
            case Publish(key, rank):
                fired.append(model.publish(key, rank, payload))
            case Pull(limit):
                fired.append(model.pull(limit))
        model.check()
    model.check_versions()
    return fired


def test_every_rule_fires() -> None:
    steps: list[tuple[Publish | Pull, str]] = [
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
    ]
    assert run([step for step, _ in steps]) == [rule for _, rule in steps]


PUBLISHES = st.builds(Publish, st.sampled_from(KEYS), st.sampled_from(RANKS))
PULLS = st.builds(Pull, st.sampled_from(LIMITS))


# Most steps publish, because no pull after the first that holds something is accepted.
@given(st.lists(st.integers(0, 7).flatmap(lambda n: PUBLISHES if n else PULLS), max_size=32))
def test_any_sequence_follows_the_rules(steps: list[Publish | Pull]) -> None:
    run(steps)
