"""Sequences of calls, checked against the rules of the two specifications."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass

import pytest
import record_queue as rq
from hypothesis import given
from hypothesis import strategies as st

RANK_MIN, RANK_MAX = -(2**63), 2**63 - 1
KEYS = ["", "a", "\u00e9", "e\u0301", "\ud800"]
RANKS = [RANK_MIN - 1, RANK_MIN, -1, 0, 1, RANK_MAX, RANK_MAX + 1]
LIMITS = [None, -(10**100), 0, 1, 2, 10**100]
ENDINGS = {
    "returned": "CallbackStepReturns",
    "raised_error": "CallbackStepRaisesError",
    "raised_stop": "CallbackStepRaisesStop",
}


class Stop(BaseException):
    """A non-`Exception` stop signal."""


@dataclass(frozen=True)
class Publish:
    """A publish. Its payload is the index of the step."""

    key: str
    rank: int
    ending: str = "returned"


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
    endings: tuple[str, ...] = ()


@dataclass(frozen=True)
class WithExit:
    """A `with` block over a held set, ending as `block` says."""

    back: int
    block: str = "returned"
    endings: tuple[str, ...] = ()
    release_inside: bool = False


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


type Step = Publish | Pull | PullMore | Release | WithExit | Ack | Nack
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


def assert_unchanged(answer: object, expected: BaseException | None) -> None:
    assert expected is not None and answer is expected
    assert answer.__cause__ is None and answer.__context__ is None
    assert not answer.__suppress_context__ and not hasattr(answer, "__notes__")


class Model:
    """A queue, and what the rules say it stores."""

    def __init__(self, *, on_shed: bool = False) -> None:
        self.with_callback = on_shed
        self._endings: Iterator[str] = iter(())
        self._calls: list[tuple[rq.Shed[int], BaseException | None]] = []
        self.queue: rq.RecordQueue[int] = rq.RecordQueue(on_shed=self._on_shed if on_shed else None)
        self.records: dict[str, Record] = {}
        self.next_arrival = 0
        self.sets = [Set(self.queue.pull(), [], [], rq.Ended((), ()))]
        self.freed: list[str] = []
        """The `Freed` rules that fired, in order."""
        self.delivery: list[str] = []
        """The delivery rules that fired, in order."""

    def _on_shed(self, shed: rq.Shed[int]) -> None:
        """Check the state that the call has committed, and then end as the step says."""
        self.check()
        ending = next(self._endings, "returned")
        error: BaseException | None = None
        if ending == "raised_error":
            error = ValueError(f"fail {len(self._calls)}")
        elif ending == "raised_stop":
            error = Stop("stop")
        self._calls.append((shed, error))
        if error is not None:
            raise error

    def _answer(self, call: Callable[[], object], endings: tuple[str, ...] = ()) -> object:
        """Return what the call returns or raises, once the model has the state it commits."""
        self._endings, self._calls = iter(endings), []
        try:
            return call()
        except UnicodeEncodeError:
            return UnicodeEncodeError
        except rq.Refusal as refusal:
            return type(refusal), refusal.args
        except (rq.OnShedFailed, LookupError, Stop) as error:
            return error

    def _check_delivery(
        self,
        start: str,
        answer: object,
        expected: object,
        shed_list: list[rq.Shed[int]],
        endings: tuple[str, ...],
        block: str | None = None,
        block_error: BaseException | None = None,
    ) -> None:
        """Walk the `Delivery` rules, and check each call and the answer."""
        no_block = block in (None, "returned")
        if not self.with_callback or not shed_list:
            self.delivery.append(f"{start}WithoutCallback")
            assert not self._calls
            if no_block:
                assert answer == expected
            else:
                assert_unchanged(answer, block_error)
            return
        self.delivery.append(f"{start}StartsDelivery")
        ran = [*endings, *["returned"] * len(shed_list)][: len(shed_list)]
        if "raised_stop" in ran:
            ran = ran[: ran.index("raised_stop") + 1]
        assert [shed for shed, _ in self._calls] == shed_list[: len(ran)]
        self.delivery.extend(ENDINGS[ending] for ending in ran)
        failed = tuple(
            call for call, ending in zip(self._calls, ran, strict=True) if ending == "raised_error"
        )
        stopped = ran[-1] == "raised_stop"
        rule = only_rule(
            {
                "DeliveryClean": not stopped and not failed and no_block,
                "DeliveryCleanReraisesBlock": not stopped and not failed and not no_block,
                "DeliveryFailedNoBlockError": not stopped and bool(failed) and no_block,
                "DeliveryFailedOverBlockError": not stopped
                and bool(failed)
                and block == "raised_error",
                "DeliveryFailedUnderBlockStop": not stopped
                and bool(failed)
                and block == "raised_stop",
                "DeliveryStoppedNoBlockError": stopped and no_block,
                "DeliveryStoppedWithBlockError": stopped and not no_block,
            }
        )
        self.delivery.append(rule)
        match rule:
            case "DeliveryClean":
                assert answer == expected
            case "DeliveryCleanReraisesBlock":
                assert_unchanged(answer, block_error)
            case "DeliveryFailedNoBlockError" | "DeliveryFailedOverBlockError":
                assert type(answer) is rq.OnShedFailed and answer.failures == failed
                assert answer.__cause__ is block_error and answer.__context__ is block_error
                assert answer.__suppress_context__ is (block_error is not None)
                assert answer.__notes__ == [
                    f"{shed.key!r}@{shed.rank}: ValueError: {error}" for shed, error in failed
                ]
                if block_error is not None:
                    assert not hasattr(block_error, "__notes__")
            case "DeliveryFailedUnderBlockStop":
                assert block_error is not None and answer is block_error
                assert answer.__cause__ is None and answer.__context__ is None
                assert not answer.__suppress_context__
                assert getattr(answer, "__notes__", []) == [
                    f"on_shed failed for {len(failed)} shed version(s)"
                ]
            case _:
                stop = self._calls[-1][1]
                assert stop is not None and answer is stop
                assert stop.__cause__ is None and stop.__context__ is block_error
                assert not stop.__suppress_context__
                notes = [f"on_shed failed for {len(failed)} shed version(s)"] if failed else []
                assert getattr(stop, "__notes__", []) == notes
                if block_error is not None:
                    assert not hasattr(block_error, "__notes__")

    def open_set(self) -> Set | None:
        return next((held for held in self.sets if held.result is None), None)

    def set(self, back: int) -> Set:
        """Return the held set that many pulls before the newest."""
        return self.sets[-1 - back % len(self.sets)]

    def in_order(self) -> list[tuple[str, Record]]:
        return sorted(self.records.items(), key=lambda item: (item[1].position, item[0]))

    def publish(self, key: str, rank: int, payload: int, ending: str = "returned") -> str:
        """Publish, check the answer, and return the rule that fired."""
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
        expected: object
        shed: rq.Shed[int] | None = None
        match rule, record:
            case "RefusePublishBrokenKey", _:
                expected = UnicodeEncodeError
            case "RefusePublishRankOutOfRange", _:
                expected = rq.RankOutOfRange, (key,)
            case "RefusePublishEqualRank", _:
                expected = rq.EqualRank, (key,)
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
        answer = self._answer(
            lambda: self.queue.publish(key, rank=rank, payload=payload), (ending,)
        )
        if rule.startswith("Refuse"):
            assert not self._calls and answer == expected
            return rule
        self.next_arrival += 1
        shed_list = [shed] if shed is not None else []
        self._check_delivery("OnPublish", answer, expected, shed_list, (ending,))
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
        is_open = held.result is None
        valid_key = is_utf8(key)
        delegated = is_open and valid_key
        # The record's mark, if the core is asked and holds it.
        mark = record.mark if delegated and record is not None and record.held else None
        rules = {
            f"Refuse{call}Ended": (not is_open, rq.HeldSetEnded),
            f"Refuse{call}BrokenKey": (is_open and not valid_key, rq.RecordNotHeld),
            f"{call}MarksRecord": (mark is rq.Mark.UNSETTLED, None),
            f"{call}Repeats": (mark is new, None),
            f"Refuse{call}NotHeld": (delegated and mark is None, rq.RecordNotHeld),
            f"Refuse{call}MarkConflict": (mark is other, rq.MarkConflict),
        }
        rule = only_rule({name: applies for name, (applies, _) in rules.items()})
        if rule == f"{call}MarksRecord":
            assert record is not None
            record.mark, record.note = new, note
            held.views = self.held_views()
        refusal_type = rules[rule][1]
        assert answer == ((refusal_type, (key,)) if refusal_type is not None else None)
        return rule

    def release(self, back: int, endings: tuple[str, ...]) -> str:
        """Release a held set, check the answer, and return the rule that fired."""
        held = self.set(back)
        rule = only_rule(
            {
                "ReleaseOpenHeldSet": held.result is None,
                "ReleaseEndedHeldSet": held.result is not None,
            }
        )
        if rule == "ReleaseEndedHeldSet":
            assert self._answer(held.handle.release) == held.result and not self._calls
            return rule
        held.result, shed_list = self.free()
        answer = self._answer(held.handle.release, endings)
        self._check_delivery("OnCoreEnded", answer, held.result, shed_list, endings)
        return rule

    def with_exit(
        self, back: int, block: str, endings: tuple[str, ...], release_inside: bool = False
    ) -> str:
        """Enter and exit a `with` block over a held set, and return the exit rule that fired."""
        held = self.set(back)
        block_error: BaseException | None = (
            LookupError("block")
            if block == "raised_error"
            else Stop("block")
            if block == "raised_stop"
            else None
        )
        entered: list[rq.HeldSet[int]] = []
        released: list[rq.Ended[int]] = []
        raised_inside: list[BaseException] = []

        def enter_and_exit() -> None:
            with held.handle as entered_set:
                entered.append(entered_set)
                if release_inside:
                    try:
                        released.append(held.handle.release())
                    except BaseException as err:
                        raised_inside.append(err)
                        raise
                if block_error is not None:
                    raise block_error

        if release_inside:
            assert held.result is None
            held.result, shed_list = self.free()
            answer = self._answer(enter_and_exit, endings)
            assert len(entered) == 1 and entered[0] is held.handle
            if raised_inside:
                self._check_delivery("OnCoreEnded", answer, held.result, shed_list, endings)
                assert len(raised_inside) == 1 and answer is raised_inside[0]
                return "ExitWithBlockAlreadyEndedError"
            assert released == [held.result]
            self._check_delivery("OnCoreEnded", released[0], held.result, shed_list, endings)
            rule = only_rule(
                {
                    "ExitWithBlockAlreadyEndedClean": block == "returned",
                    "ExitWithBlockAlreadyEndedError": block != "returned",
                }
            )
            if rule == "ExitWithBlockAlreadyEndedClean":
                assert answer is None
            else:
                assert_unchanged(answer, block_error)
            return rule

        is_open = held.result is None
        rule = only_rule(
            {
                "ExitWithBlockOpen": is_open,
                "ExitWithBlockAlreadyEndedClean": not is_open and block == "returned",
                "ExitWithBlockAlreadyEndedError": not is_open and block != "returned",
            }
        )
        if rule == "ExitWithBlockOpen":
            held.result, shed_list = self.free()
            answer = self._answer(enter_and_exit, endings)
            assert len(entered) == 1 and entered[0] is held.handle
            self._check_delivery(
                "OnCoreEnded", answer, None, shed_list, endings, block, block_error
            )
            return rule
        answer = self._answer(enter_and_exit, endings)
        assert len(entered) == 1 and entered[0] is held.handle
        assert not self._calls
        if rule == "ExitWithBlockAlreadyEndedClean":
            assert answer is None
        else:
            assert_unchanged(answer, block_error)
        return rule

    def free(self) -> tuple[rq.Ended[int], list[rq.Shed[int]]]:
        """Take the `Freed` rule of each held record, in order, and return what they shed."""
        shed_list: list[rq.Shed[int]] = []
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
                shed_list.append(rq.Shed(key, *record.held, rq.ShedReason.SUPERSEDED, None))
            if rule.startswith("DeadLetter"):
                shed_list.append(rq.Shed(key, *record.held, rq.ShedReason.NACKED, record.note))
            if rule in ("ConsumeAckedRecord", "DeadLetterNackedRecord"):
                del self.records[key]
                continue
            position = record.position
            if rule.endswith("QueueDeferred"):
                assert record.deferred_position is not None
                position = record.deferred_position
            self.records[key] = Record(record.rank, record.payload, position)
        ended = rq.Ended(
            tuple(shed for shed in shed_list if shed.reason is rq.ShedReason.NACKED),
            tuple(shed for shed in shed_list if shed.reason is rq.ShedReason.SUPERSEDED),
        )
        return ended, shed_list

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
        for key in list(self.records):
            self.publish(key, RANK_MAX, -1)


def run(steps: list[Step], *, on_shed: bool = False) -> tuple[list[str], list[str], list[str]]:
    """Take each step, and check its answer and the queue after it.

    Return the rule that each step fired, the `Freed` rules that releases fired, and the delivery
    rules that ran.
    """
    model = Model(on_shed=on_shed)
    fired = []
    for payload, step in enumerate(steps):
        match step:
            case Publish(key, rank, ending):
                fired.append(model.publish(key, rank, payload, ending))
            case Pull(limit):
                fired.append(model.pull(limit))
            case PullMore(back, limit):
                fired.append(model.pull_more(back, limit))
            case Release(back, endings):
                fired.append(model.release(back, endings))
            case WithExit(back, block, endings, release_inside):
                fired.append(model.with_exit(back, block, endings, release_inside))
            case Ack(back, key):
                fired.append(model.mark("Ack", back, key))
            case Nack(back, key, noted):
                fired.append(model.mark("Nack", back, key, payload if noted else None))
        model.check()
    delivery = list(model.delivery)
    model.check_versions()
    return fired, model.freed, delivery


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
    fired, _, _ = run([step for step, _ in steps])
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
    fired, freed, _ = run([step for step, _ in steps])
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


def test_every_delivery_rule_fires() -> None:
    first = "e\u0301"
    publish = "OnPublishStartsDelivery"
    release = "OnCoreEndedStartsDelivery"
    returned = "CallbackStepReturns"
    failed = "CallbackStepRaisesError"
    stopped = "CallbackStepRaisesStop"
    clean = "DeliveryClean"
    reported = "DeliveryFailedNoBlockError"
    propagated = "DeliveryStoppedNoBlockError"

    steps: list[tuple[Step, str, list[str]]] = [
        (Release(0), "ReleaseEndedHeldSet", []),
        (Publish(first, 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
        (Publish(first, 1), "Supersede", [publish, returned, clean]),
        (Publish(first, RANK_MAX + 1), "RefusePublishRankOutOfRange", []),
        (Publish("\ud800", 0), "RefusePublishBrokenKey", []),
        (Publish(first, 2, "raised_error"), "Supersede", [publish, failed, reported]),
        (Publish(first, 2), "RefusePublishEqualRank", []),
        (Publish(first, 1, "raised_error"), "DropStalePublish", [publish, failed, reported]),
        (Publish(first, 1), "DropStalePublish", [publish, returned, clean]),
        (Publish(first, 3, "raised_stop"), "Supersede", [publish, stopped, propagated]),
        (Publish(first, 3), "RefusePublishEqualRank", []),
        # Hold three keys in non-key order; empty-shed release, first deferral, deferred supersede.
        (Publish("a", 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
        (Publish("", 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
        (Pull(None), "PullOpensHeldSet", []),
        (Release(0), "ReleaseOpenHeldSet", ["OnCoreEndedWithoutCallback"]),
        (Pull(None), "PullOpensHeldSet", []),
        (Publish(first, 4), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
        (Publish(first, 5), "Supersede", [publish, returned, clean]),
        (Publish("a", 1), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
        (Publish("", 1), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
        (Release(0), "ReleaseOpenHeldSet", [release, returned, returned, returned, clean]),
        (Release(0), "ReleaseEndedHeldSet", []),
    ]
    # Release after mixed errors, a first stop, and a stop after one or two errors.
    for rank, endings, rules in (
        (6, ("raised_error", "returned", "raised_error"), [failed, returned, failed, reported]),
        (7, ("raised_stop",), [stopped, propagated]),
        (8, ("raised_error", "raised_stop"), [failed, stopped, propagated]),
        (9, ("raised_error", "raised_error", "raised_stop"), [failed, failed, stopped, propagated]),
    ):
        steps.extend(
            [
                (Pull(None), "PullOpensHeldSet", []),
                *(
                    (Publish(key, rank), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"])
                    for key in (first, "a", "")
                ),
                (Release(0, endings), "ReleaseOpenHeldSet", [release, *rules]),
                (Release(0), "ReleaseEndedHeldSet", []),
            ]
        )
    fired, _, delivery = run([step for step, _, _ in steps], on_shed=True)
    assert fired == [rule for _, rule, _ in steps]
    assert delivery == [rule for _, _, rules in steps for rule in rules]


def test_every_with_block_rule_fires() -> None:
    first = "e\u0301"
    start = "OnCoreEndedStartsDelivery"
    no_cb = "OnCoreEndedWithoutCallback"
    returned = "CallbackStepReturns"
    failed = "CallbackStepRaisesError"
    stopped = "CallbackStepRaisesStop"

    # Without `on_shed`: empty pull, already-released hold, and non-empty shed on all block endings.
    no_cb_steps: list[tuple[Step, str, list[str]]] = [
        (WithExit(0, "returned"), "ExitWithBlockAlreadyEndedClean", []),
        (WithExit(0, "raised_error"), "ExitWithBlockAlreadyEndedError", []),
        (WithExit(0, "raised_stop"), "ExitWithBlockAlreadyEndedError", []),
        (Publish("a", 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
    ]
    for rank, block in enumerate(("returned", "raised_error", "raised_stop"), start=1):
        no_cb_steps.extend(
            [
                (Pull(None), "PullOpensHeldSet", []),
                (Publish("a", rank), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
                (WithExit(0, block), "ExitWithBlockOpen", [no_cb]),
            ]
        )
    no_cb_steps.extend(
        [
            (WithExit(0, "returned"), "ExitWithBlockAlreadyEndedClean", []),
            (WithExit(0, "raised_error"), "ExitWithBlockAlreadyEndedError", []),
            (WithExit(0, "raised_stop"), "ExitWithBlockAlreadyEndedError", []),
        ]
    )
    fired, _, delivery = run([step for step, _, _ in no_cb_steps], on_shed=False)
    assert fired == [rule for _, rule, _ in no_cb_steps]
    assert delivery == [rule for _, _, rules in no_cb_steps for rule in rules]

    # With `on_shed`: empty pull, empty-shed open exit, all 7 outcome-matrix rows, and ended exit.
    cb_steps: list[tuple[Step, str, list[str]]] = [
        (WithExit(0, "returned"), "ExitWithBlockAlreadyEndedClean", []),
        (WithExit(0, "raised_error"), "ExitWithBlockAlreadyEndedError", []),
        (WithExit(0, "raised_stop"), "ExitWithBlockAlreadyEndedError", []),
        (Publish(first, 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
        (Publish("", 0), "PublishNewKey", ["OnPublishWithoutCallback"]),
    ]
    for block in ("returned", "raised_error", "raised_stop"):
        cb_steps.extend(
            [
                (Pull(None), "PullOpensHeldSet", []),
                (WithExit(0, block), "ExitWithBlockOpen", [no_cb]),
            ]
        )

    cases: list[tuple[str, tuple[str, ...], list[str]]] = [
        ("returned", ("returned", "returned", "returned"), [returned] * 3 + ["DeliveryClean"]),
        (
            "raised_error",
            ("returned", "returned", "returned"),
            [returned] * 3 + ["DeliveryCleanReraisesBlock"],
        ),
        (
            "raised_stop",
            ("returned", "returned", "returned"),
            [returned] * 3 + ["DeliveryCleanReraisesBlock"],
        ),
        (
            "returned",
            ("raised_error", "returned", "raised_error"),
            [failed, returned, failed, "DeliveryFailedNoBlockError"],
        ),
        (
            "raised_error",
            ("raised_error", "returned", "raised_error"),
            [failed, returned, failed, "DeliveryFailedOverBlockError"],
        ),
        (
            "raised_stop",
            ("raised_error", "returned", "returned"),
            [failed, returned, returned, "DeliveryFailedUnderBlockStop"],
        ),
        ("returned", ("raised_stop",), [stopped, "DeliveryStoppedNoBlockError"]),
        (
            "returned",
            ("raised_error", "raised_stop"),
            [failed, stopped, "DeliveryStoppedNoBlockError"],
        ),
        ("raised_error", ("raised_stop",), [stopped, "DeliveryStoppedWithBlockError"]),
        (
            "raised_error",
            ("raised_error", "raised_stop"),
            [failed, stopped, "DeliveryStoppedWithBlockError"],
        ),
        ("raised_stop", ("raised_stop",), [stopped, "DeliveryStoppedWithBlockError"]),
        (
            "raised_stop",
            ("raised_error", "raised_stop"),
            [failed, stopped, "DeliveryStoppedWithBlockError"],
        ),
    ]
    for rank, (block, endings, rules) in enumerate(cases, start=1):
        ended_rule = (
            "ExitWithBlockAlreadyEndedClean"
            if block == "returned"
            else "ExitWithBlockAlreadyEndedError"
        )
        cb_steps.extend(
            [
                (Publish("a", rank), "PublishNewKey", ["OnPublishWithoutCallback"]),
                (Pull(None), "PullOpensHeldSet", []),
                (Publish(first, rank), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
                (Nack(0, "a", True), "NackMarksRecord", []),
                (Publish("", rank), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
                (WithExit(0, block, endings), "ExitWithBlockOpen", [start, *rules]),
                (WithExit(0, block), ended_rule, []),
            ]
        )
    # Release inside the block for all three block endings, plus a failing inner release.
    inner_cases: list[tuple[str, tuple[str, ...], list[str], str]] = [
        (
            "returned",
            ("returned",),
            [start, returned, "DeliveryClean"],
            "ExitWithBlockAlreadyEndedClean",
        ),
        (
            "raised_error",
            ("returned",),
            [start, returned, "DeliveryClean"],
            "ExitWithBlockAlreadyEndedError",
        ),
        (
            "raised_stop",
            ("returned",),
            [start, returned, "DeliveryClean"],
            "ExitWithBlockAlreadyEndedError",
        ),
        (
            "returned",
            ("raised_error",),
            [start, failed, "DeliveryFailedNoBlockError"],
            "ExitWithBlockAlreadyEndedError",
        ),
    ]
    for rank, (block, endings, rules, exit_rule) in enumerate(inner_cases, start=len(cases) + 1):
        cb_steps.extend(
            [
                (Pull(1), "PullOpensHeldSet", []),
                (Publish(first, rank), "DeferBehindHeldVersion", ["OnPublishWithoutCallback"]),
                (WithExit(0, block, endings, release_inside=True), exit_rule, rules),
            ]
        )
    fired, _, delivery = run([step for step, _, _ in cb_steps], on_shed=True)
    assert fired == [rule for _, rule, _ in cb_steps]
    assert delivery == [rule for _, _, rules in cb_steps for rule in rules]


ENDING = st.sampled_from(list(ENDINGS))
# The open set, if there is one, is 0 back.
BACKS = st.sampled_from([0, 0, 1, 2])
PUBLISHES = st.builds(Publish, st.sampled_from(KEYS), st.sampled_from(RANKS), ENDING)
PULLS = st.builds(Pull, st.sampled_from(LIMITS))
PULL_MORES = st.builds(PullMore, BACKS, st.sampled_from(LIMITS))
RELEASES = st.builds(Release, BACKS, st.lists(ENDING, max_size=4).map(tuple))
WITH_EXITS = st.builds(WithExit, BACKS, ENDING, st.lists(ENDING, max_size=4).map(tuple))
ACKS = st.builds(Ack, BACKS, st.sampled_from(KEYS))
NACKS = st.builds(Nack, BACKS, st.sampled_from(KEYS), st.booleans())
STEPS = st.sampled_from(
    [PUBLISHES] * 6 + [PULLS] * 2 + [PULL_MORES, RELEASES, WITH_EXITS] + [ACKS, NACKS] * 3
).flatmap(lambda steps: steps)


# Shorter sequences seldom end a marked record that a newer version waits behind.
@given(st.booleans(), st.lists(STEPS, min_size=40, max_size=48))
def test_any_sequence_follows_the_rules(on_shed: bool, steps: list[Step]) -> None:
    run(steps, on_shed=on_shed)
