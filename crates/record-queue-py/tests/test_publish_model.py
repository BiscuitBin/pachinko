"""Sequences of publishes, checked against the rules of the two specifications."""

import record_queue as rq
from hypothesis import given
from hypothesis import strategies as st

RANK_MIN, RANK_MAX = -(2**63), 2**63 - 1
KEYS = ["", "a", "\u00e9", "e\u0301", "\ud800"]
RANKS = [RANK_MIN - 1, RANK_MIN, -1, 0, 1, RANK_MAX, RANK_MAX + 1]


def publish(queue: rq.RecordQueue[int], key: str, rank: int, payload: int) -> object:
    """Publish, and return the answer, or a refusal's type and arguments."""
    try:
        return queue.publish(key, rank=rank, payload=payload)
    except UnicodeEncodeError:
        return UnicodeEncodeError
    except rq.Refusal as refusal:
        return type(refusal), refusal.args


def run(steps: list[tuple[str, int]]) -> list[str]:
    """Publish each `(key, rank)` with its index as the payload, and return the rules that fired.

    Each answer and key set must match the rules. Final probes check ranks, and also payloads
    for ranks below RANK_MAX.
    """
    queue: rq.RecordQueue[int] = rq.RecordQueue()
    records: dict[str, tuple[int, int]] = {}
    fired = []
    for payload, (key, rank) in enumerate(steps):
        answer = publish(queue, key, rank, payload)
        # Each rule's `requires` clauses. Every queue here is ready, and every record queued.
        utf8 = not any("\ud800" <= char <= "\udfff" for char in key)
        valid = utf8 and RANK_MIN <= rank <= RANK_MAX
        stored_rank, stored_payload = records.get(key, (None, None))
        exists = valid and stored_rank is not None
        holds = {
            "RefusePublishBrokenKey": not utf8,
            "RefusePublishRankOutOfRange": utf8 and not RANK_MIN <= rank <= RANK_MAX,
            "PublishNewKey": valid and stored_rank is None,
            "Supersede": exists and rank > stored_rank,
            "DropStalePublish": exists and rank < stored_rank,
            "RefusePublishEqualRank": exists and rank == stored_rank,
        }
        [rule] = [rule for rule, held in holds.items() if held]
        # The same rule's `ensures` clauses.
        match rule:
            case "RefusePublishBrokenKey":
                expected = UnicodeEncodeError
            case "RefusePublishRankOutOfRange":
                expected = rq.RankOutOfRange, (key,)
            case "RefusePublishEqualRank":
                expected = rq.EqualRank, (key,)
            case "PublishNewKey":
                records[key] = (rank, payload)
                expected = rq.Published(rq.Outcome.NEW_KEY, None)
            case "Supersede":
                assert stored_rank is not None
                records[key] = (rank, payload)
                shed = rq.Shed(key, stored_rank, stored_payload, rq.ShedReason.SUPERSEDED, None)
                expected = rq.Published(rq.Outcome.SUPERSEDED, shed)
            case _:
                assert rule == "DropStalePublish"
                shed = rq.Shed(key, rank, payload, rq.ShedReason.STALE, None)
                expected = rq.Published(rq.Outcome.STALE, shed)
        assert answer == expected
        assert len(queue) == len(records)
        assert [key for key in KEYS if key in queue] == [key for key in KEYS if key in records]
        fired.append(rule)
    # The highest rank sheds any lower stored version, and is refused by an equal one.
    for key, (rank, payload) in records.items():
        shed = rq.Shed(key, rank, payload, rq.ShedReason.SUPERSEDED, None)
        superseded = rq.Published(rq.Outcome.SUPERSEDED, shed)
        expected = (rq.EqualRank, (key,)) if rank == RANK_MAX else superseded
        assert publish(queue, key, RANK_MAX, -1) == expected
    return fired


def test_every_rule_fires() -> None:
    steps = [
        ("a", RANK_MIN),
        ("a", 0),
        ("a", -1),
        ("a", 0),
        ("\u00e9", RANK_MAX),
        ("e\u0301", 0),
        ("", 0),
        ("a", RANK_MAX + 1),
        ("a", RANK_MIN - 1),
        ("\ud800", RANK_MAX + 1),
    ]
    assert run(steps) == [
        "PublishNewKey",
        "Supersede",
        "DropStalePublish",
        "RefusePublishEqualRank",
        "PublishNewKey",
        "PublishNewKey",
        "PublishNewKey",
        "RefusePublishRankOutOfRange",
        "RefusePublishRankOutOfRange",
        "RefusePublishBrokenKey",
    ]


@given(st.lists(st.tuples(st.sampled_from(KEYS), st.sampled_from(RANKS)), max_size=32))
def test_any_sequence_follows_the_rules(steps: list[tuple[str, int]]) -> None:
    run(steps)
