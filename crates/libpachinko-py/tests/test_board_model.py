"""Two boards on one clock, checked against the rules of their specification after every step.

The model is written from the `requires` clauses. It knows by hand which keys name a record, and it
counts time in whole microseconds.
"""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import libpachinko as lp
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule, run_state_machine_as_test

MIN, MAX = -(2**63), 2**63 - 1
# Whether the specification has the key as part of a record name.
POCKET_KEYS = {"q": True, "tenant/a": True, "tenant//a": False, "\ud800": False}
RECORD_KEYS = {"k": True, "j": True, "a/b": False, "\udfff": False}
RANKS = [MIN - 1, MIN, *range(6), MAX, MAX + 1]
TTLS = [0, 10_000]

type Version = tuple[int, bytes, lp.TraceContext | None]


def moment(micros: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(microseconds=micros)


def whole(micros: int) -> int:
    return micros - micros % 1000


@dataclass
class Model:
    """What the rules say one board holds."""

    ttl: int
    latest: int = 0
    pockets: set[str] = field(default_factory=set)
    highest: dict[tuple[str, str], Version] = field(default_factory=dict)
    discards: list[lp.Discard] = field(default_factory=list)

    def rule(self, pocket_key: str, record_key: str, rank: int) -> str:
        """Return the one rule whose `requires` clauses all hold."""
        in_range = MIN <= rank <= MAX
        named = in_range and POCKET_KEYS[pocket_key] and RECORD_KEYS[record_key]
        exists = named and pocket_key in self.pockets
        highest = self.highest.get((pocket_key, record_key))
        rules = {
            "RefusePublishRankOutOfRange": not in_range,
            "RefusePublishInvalidRecordName": in_range and not named,
            "PublishIntoNewPocket": named and not exists,
            "PublishShedsNothing": exists and highest is None,
            "PublishShedsVersion": exists and highest is not None and highest[0] != rank,
            "RefusePublishEqualRank": exists and highest is not None and highest[0] == rank,
        }
        (fired,) = (name for name, holds in rules.items() if holds)
        return fired

    def publish(self, now: int, pocket_key: str, record_key: str, version: Version) -> object:
        """Return the outcome, or the class of the refusal."""
        key = pocket_key, record_key
        match self.rule(*key, version[0]):
            case "RefusePublishRankOutOfRange":
                return lp.RankOutOfRange
            case "RefusePublishInvalidRecordName":
                return lp.InvalidRecordName
            case "RefusePublishEqualRank":
                return lp.EqualRank
            case "PublishIntoNewPocket":
                self.pockets.add(pocket_key)
                self.highest[key] = version
                return lp.Outcome.CREATED
            case "PublishShedsNothing":
                self.highest[key] = version
                return lp.Outcome.NEW_KEY
        lost, won = sorted([self.highest[key], version], key=lambda version: version[0])
        self.highest[key] = won
        stale = lost is version
        reason = lp.ShedReason.STALE if stale else lp.ShedReason.SUPERSEDED
        self.latest = max(now, self.latest)
        times = moment(self.latest), moment(self.latest + self.ttl)
        self.discards.append(lp.Discard(*key, *lost, reason, *times))
        return lp.Outcome.STALE if stale else lp.Outcome.SUPERSEDED


def test_any_sequence_follows_the_rules() -> None:
    reached = set()

    class Boards(RuleBasedStateMachine):
        def __init__(self) -> None:
            super().__init__()
            self.clock = lp.FakeClock()
            self.now = 0
            self.pairs = [
                (
                    lp.Board.start(clock=self.clock, discard_ttl=timedelta(microseconds=ttl)),
                    Model(ttl),
                )
                for ttl in TTLS
            ]

        @rule(step=st.sampled_from([0, 500, 1000, 1999, 7_000_000]))
        def advance(self, step: int) -> None:
            self.clock.advance(timedelta(microseconds=step))
            self.now += whole(step)

        @rule(to=st.integers(0, 10_000_000))
        def set_clock(self, to: int) -> None:
            self.clock.set(moment(to))
            self.now = whole(to)

        @rule(
            board=st.sampled_from(range(len(TTLS))),
            pocket_key=st.sampled_from(list(POCKET_KEYS)),
            record_key=st.sampled_from(list(RECORD_KEYS)),
            rank=st.sampled_from(RANKS),
            payload=st.binary(max_size=3),
            trace=st.none() | st.builds(lp.TraceContext, st.sampled_from("ab"), st.none()),
        )
        def publish(
            self,
            board: int,
            pocket_key: str,
            record_key: str,
            rank: int,
            payload: bytes,
            trace: lp.TraceContext | None,
        ) -> None:
            actual, model = self.pairs[board]
            expected = model.publish(self.now, pocket_key, record_key, (rank, payload, trace))
            try:
                answer: object = actual.publish(
                    pocket_key, record_key, rank=rank, payload=payload, trace_context=trace
                )
            except lp.Refusal as refusal:
                answer = type(refusal)
            assert answer is expected
            reached.add(answer)

        @invariant()
        def shows_what_the_model_holds(self) -> None:
            assert self.clock.now() == moment(self.now)
            for board, model in self.pairs:
                assert board.latest == moment(model.latest)
                assert board.discards == tuple(model.discards)

    run_state_machine_as_test(Boards)
    assert reached == {*lp.Outcome, lp.RankOutOfRange, lp.InvalidRecordName, lp.EqualRank}
