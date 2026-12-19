"""The invariant checker: a positive control for each of the 48 invariants.

Each control takes BASE, a hand-built snapshot that breaks no invariant, makes
one change, and asserts the exact set of invariants `check` names. Asserting
the exact set, not mere membership, means a control cannot pass because some
other invariant fired. Where the specification makes a second invariant fire
with the first, the control names both and says why.
"""

import unittest
from collections import Counter
from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from enum import IntEnum
from fractions import Fraction

from pachinko_double.inspection import Snapshot
from pachinko_double.invariants import REGISTRY, check
from pachinko_double.model import LeaseStatus, Mark, PocketStatus

from .fixtures import config, held, lease, letter, pocket, queued, shed, snapshot, v7

UNSETTLED = held("p", "u", position=1)
ACKED = held("p", "a", position=2, mark=Mark.ACKED)
NACKED = held("p", "n", position=3, mark=Mark.NACKED, nacked_at=5)
DEFERRED = held(
    "p", "d", rank=2, payload=b"new", position=4, held_rank=1, held_payload=b"old", deferred_position=40
)
WAITING = queued("p", "w", position=5)
IN_QUEUED = queued("q", "x", position=11)
IN_PARKED = queued("k", "y", position=31)

LEASED = pocket("p", PocketStatus.LEASED, position=0)
QUEUED = pocket("q", PocketStatus.QUEUED, position=10)
IDLE = pocket("i", PocketStatus.IDLE, position=None)
PARKED = pocket("k", PocketStatus.PARKED, position=None, consecutive_expiries=3)

ACTIVE = lease(v7(0, 2), "p", "c", granted_at=0, expires_at=300)
RELEASED = lease(v7(0, 1), "q", "d", LeaseStatus.RELEASED, granted_at=0, expires_at=300, ended_at=10)

BASE = snapshot(
    next_position=100,
    latest=10,
    pockets=(LEASED, QUEUED, IDLE, PARKED),
    records=(UNSETTLED, ACKED, NACKED, DEFERRED, WAITING, IN_QUEUED, IN_PARKED),
    leases=(RELEASED, ACTIVE),
    superseded=(shed("p", "u", shed_at=3, expires_at=8),),
    dead_letters=(letter("q", "z", nacked_by="d", nacked_at=4, expires_at=9),),
)


def swap[T](items: tuple[T, ...], old: T, new: T) -> tuple[T, ...]:
    assert old in items
    return tuple(new if item is old else item for item in items)


class CheckerTestCase(unittest.TestCase):
    def assert_names(self, state: Snapshot, expected: set[str]) -> None:
        named = {violation.invariant for violation in check(state)}
        self.assertEqual(named, expected)


class CleanStatesTest(CheckerTestCase):
    def test_the_base_snapshot_breaks_nothing(self) -> None:
        self.assertEqual(check(BASE), ())

    def test_an_empty_queue_breaks_nothing(self) -> None:
        self.assertEqual(check(snapshot(next_position=0)), ())
        self.assertEqual(check(snapshot(next_position=0, latest=-1)), ())

    def test_zero_ttls_and_a_limit_of_one_are_admitted(self) -> None:
        edge = config(lease_ttl=0, superseded_ttl=0, dead_letter_ttl=0, max_consecutive_expiries=1, max_pull_batch=1)
        self.assertEqual(check(snapshot(config=edge)), ())

    def test_the_registry_holds_48_invariants(self) -> None:
        self.assertEqual(len(REGISTRY), 48)

    def test_check_names_every_violation_with_a_witness_each(self) -> None:
        state = replace(BASE, records=swap(swap(BASE.records, UNSETTLED, replace(UNSETTLED, nacked_at=1)), ACKED, replace(ACKED, nacked_at=2)))
        violations = check(state)
        self.assertEqual([v.invariant for v in violations], ["OnlyNackedHasNackTime", "OnlyNackedHasNackTime"])
        self.assertIn("'u'", violations[0].witness)
        self.assertIn("'a'", violations[1].witness)


class PocketControlsTest(CheckerTestCase):
    # invariant-control: PocketKeyValid
    def test_an_idle_pocket_with_an_invalid_key(self) -> None:
        for bad in ("", "a//b", ".", "p" * 1023, "\ud800"):
            with self.subTest(key=repr(bad)):
                bad_idle = replace(IDLE, key=bad)
                self.assert_names(replace(BASE, pockets=swap(BASE.pockets, IDLE, bad_idle)), {"PocketKeyValid"})

    # invariant-control: LeasedHasOneActiveLease
    def test_a_leased_pocket_with_no_active_lease(self) -> None:
        ended = replace(ACTIVE, status=LeaseStatus.RELEASED, ended_at=10)
        self.assert_names(replace(BASE, leases=swap(BASE.leases, ACTIVE, ended)), {"LeasedHasOneActiveLease"})

    # invariant-control: UnleasedHasNoActiveLease
    def test_a_queued_pocket_with_an_active_lease(self) -> None:
        extra = lease(v7(0, 3), "q", "d")
        self.assert_names(
            replace(BASE, last_lease_id=extra.id, leases=(*BASE.leases, extra)), {"UnleasedHasNoActiveLease"}
        )

    # invariant-control: IdleHasNoRecords
    def test_an_idle_pocket_with_a_record(self) -> None:
        self.assert_names(replace(BASE, records=(*BASE.records, queued("i", "v", position=21))), {"IdleHasNoRecords"})

    # invariant-control: ExpiriesWithinLimit
    def test_a_pocket_past_the_expiry_limit(self) -> None:
        over = replace(PARKED, consecutive_expiries=4)
        self.assert_names(replace(BASE, pockets=swap(BASE.pockets, PARKED, over)), {"ExpiriesWithinLimit"})


class RecordControlsTest(CheckerTestCase):
    def records(self, old: object, new: object) -> Snapshot:
        return replace(BASE, records=swap(BASE.records, old, new))

    # invariant-control: RecordNameValid
    def test_a_record_with_an_invalid_name(self) -> None:
        for bad in ("", "a/b", ".", "..", "k\0", "k" * 1023, "\ud800"):
            with self.subTest(key=repr(bad)):
                self.assert_names(self.records(WAITING, replace(WAITING, key=bad)), {"RecordNameValid"})

    def test_a_record_at_either_signed_64_bit_endpoint_breaks_nothing(self) -> None:
        for edge in (-(2**63), 2**63 - 1):
            with self.subTest(rank=edge):
                self.assert_names(self.records(WAITING, replace(WAITING, rank=edge)), set())

    def test_a_rank_too_long_for_str_still_gets_a_witness(self) -> None:
        # 10**4300 has more digits than str() converts by default; no subTest
        # label or assertion message here formats it.
        huge = 10**4300
        state = replace(
            self.records(WAITING, replace(WAITING, rank=huge)),
            superseded=(shed("p", "u", rank=-huge, shed_at=3, expires_at=8),),
            dead_letters=(letter("q", "z", rank=huge, nacked_by="d", nacked_at=4, expires_at=9),),
        )
        self.assert_names(state, {"RecordRankInRange", "SupersededRankInRange", "DeadLetterRankInRange"})
        held = self.records(DEFERRED, replace(DEFERRED, held_rank=huge))
        self.assert_names(held, {"HeldRankInRange", "HeldVersionNotNewer"})

    # invariant-control: RecordRankInRange
    def test_a_record_with_rank_outside_signed_64_bit_range(self) -> None:
        for bad in (-(2**63) - 1, 2**63):
            with self.subTest(rank=bad):
                self.assert_names(self.records(WAITING, replace(WAITING, rank=bad)), {"RecordRankInRange"})

    # invariant-control: HeldRankInRange
    def test_a_held_record_with_held_rank_below_signed_64_bit_range(self) -> None:
        self.assert_names(self.records(DEFERRED, replace(DEFERRED, held_rank=-(2**63) - 1)), {"HeldRankInRange"})

    # invariant-control: HeldVersionNotNewer
    def test_a_held_version_above_the_records_rank(self) -> None:
        self.assert_names(self.records(UNSETTLED, replace(UNSETTLED, held_rank=2)), {"HeldVersionNotNewer"})

    # invariant-control: NackedHasItsTime
    def test_a_nacked_record_with_no_nack_time(self) -> None:
        self.assert_names(self.records(NACKED, replace(NACKED, nacked_at=None)), {"NackedHasItsTime"})

    # invariant-control: OnlyNackedHasNackTime
    def test_an_unsettled_record_with_a_nack_time(self) -> None:
        self.assert_names(self.records(UNSETTLED, replace(UNSETTLED, nacked_at=5)), {"OnlyNackedHasNackTime"})

    # invariant-control: DeferredHasArrivalPosition
    def test_a_newer_version_with_no_arrival_position(self) -> None:
        newer = replace(UNSETTLED, rank=2, held_rank=1)
        self.assert_names(self.records(UNSETTLED, newer), {"DeferredHasArrivalPosition"})

    # invariant-control: OnlyDeferredHasArrivalPosition
    def test_an_arrival_position_with_nothing_deferred(self) -> None:
        self.assert_names(
            self.records(UNSETTLED, replace(UNSETTLED, deferred_position=41)), {"OnlyDeferredHasArrivalPosition"}
        )

    # invariant-control: DeferredArrivedAfterHeld
    def test_an_arrival_position_before_the_held_records(self) -> None:
        self.assert_names(self.records(DEFERRED, replace(DEFERRED, deferred_position=0)), {"DeferredArrivedAfterHeld"})

    # invariant-control: HeldCopiesAgree
    def test_held_copies_that_differ_with_nothing_deferred(self) -> None:
        self.assert_names(self.records(UNSETTLED, replace(UNSETTLED, held_payload=b"other")), {"HeldCopiesAgree"})

    # invariant-control: HeldCopiesAgree
    def test_held_copies_that_differ_only_in_trace_context_with_nothing_deferred(self) -> None:
        from pachinko_double.model import TraceContext

        ctx_a = TraceContext("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01", "a=1")
        ctx_b = TraceContext("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b8-01", "a=1")
        traced = replace(UNSETTLED, trace_context=ctx_a, held_trace_context=ctx_a)
        self.assert_names(self.records(UNSETTLED, traced), set())
        for label, bad_held in (("different context", ctx_b), ("missing held context", None)):
            with self.subTest(case=label):
                bad = replace(traced, held_trace_context=bad_held)
                self.assertEqual((bad.rank, bad.payload), (bad.held_rank, bad.held_payload))
                self.assert_names(self.records(UNSETTLED, bad), {"HeldCopiesAgree"})


class TimestampControlsTest(CheckerTestCase):
    # invariant-control: SupersededRecordNameValid
    def test_a_superseded_record_with_an_invalid_name(self) -> None:
        self.assert_names(
            replace(BASE, superseded=(shed("p", "a/b", shed_at=3, expires_at=8),)),
            {"SupersededRecordNameValid"},
        )

    # invariant-control: SupersededRankInRange
    def test_a_superseded_record_with_rank_outside_signed_64_bit_range(self) -> None:
        for bad in (-(2**63) - 1, 2**63):
            with self.subTest(rank=bad):
                self.assert_names(
                    replace(BASE, superseded=(shed("p", "u", rank=bad, shed_at=3, expires_at=8),)),
                    {"SupersededRankInRange"},
                )

    # invariant-control: ShedBeforeExpiry
    def test_a_superseded_record_shed_after_it_expires(self) -> None:
        self.assert_names(replace(BASE, superseded=(shed(shed_at=10, expires_at=5),)), {"ShedBeforeExpiry"})

    # invariant-control: DeadLetterRecordNameValid
    def test_a_dead_letter_with_an_invalid_name(self) -> None:
        bad_letter = letter("q", "..", nacked_by="d", nacked_at=4, expires_at=9)
        self.assert_names(replace(BASE, dead_letters=(bad_letter,)), {"DeadLetterRecordNameValid"})

    # invariant-control: DeadLetterRankInRange
    def test_a_dead_letter_with_rank_outside_signed_64_bit_range(self) -> None:
        for bad in (-(2**63) - 1, 2**63):
            with self.subTest(rank=bad):
                bad_letter = letter("q", "z", rank=bad, nacked_by="d", nacked_at=4, expires_at=9)
                self.assert_names(replace(BASE, dead_letters=(bad_letter,)), {"DeadLetterRankInRange"})

    # invariant-control: NackedBeforeExpiry
    def test_a_dead_letter_nacked_after_it_expires(self) -> None:
        late = letter("q", "z", nacked_by="d", nacked_at=10, expires_at=5)
        self.assert_names(replace(BASE, dead_letters=(late,)), {"NackedBeforeExpiry"})

    # invariant-control: GrantedBeforeExpiry
    def test_a_lease_granted_after_it_expires(self) -> None:
        late = replace(ACTIVE, granted_at=10, expires_at=5)
        self.assert_names(replace(BASE, leases=swap(BASE.leases, ACTIVE, late)), {"GrantedBeforeExpiry"})

    # invariant-control: EndedAfterGrant
    def test_a_lease_that_ended_before_its_grant(self) -> None:
        early = replace(RELEASED, granted_at=10, ended_at=5)
        self.assert_names(replace(BASE, leases=swap(BASE.leases, RELEASED, early)), {"EndedAfterGrant"})

    # invariant-control: GrantedNotAfterLatest
    def test_a_lease_granted_after_latest(self) -> None:
        late = replace(ACTIVE, granted_at=11)
        self.assert_names(replace(BASE, leases=swap(BASE.leases, ACTIVE, late)), {"GrantedNotAfterLatest"})

    # invariant-control: EndedNotAfterLatest
    def test_a_lease_ended_after_latest(self) -> None:
        late = replace(RELEASED, ended_at=11)
        self.assert_names(replace(BASE, leases=swap(BASE.leases, RELEASED, late)), {"EndedNotAfterLatest"})

    # invariant-control: ShedNotAfterLatest
    def test_a_superseded_record_shed_after_latest(self) -> None:
        self.assert_names(
            replace(BASE, superseded=(shed("p", "u", shed_at=11, expires_at=20),)),
            {"ShedNotAfterLatest"},
        )

    # invariant-control: HeldNackNotAfterLatest
    def test_a_held_record_nacked_after_latest(self) -> None:
        late = replace(NACKED, nacked_at=11)
        self.assert_names(replace(BASE, records=swap(BASE.records, NACKED, late)), {"HeldNackNotAfterLatest"})

    # invariant-control: DeadLetterNackNotAfterLatest
    def test_a_dead_letter_nacked_after_latest(self) -> None:
        late = letter("q", "z", nacked_by="d", nacked_at=11, expires_at=20)
        self.assert_names(replace(BASE, dead_letters=(late,)), {"DeadLetterNackNotAfterLatest"})

    def test_a_stamped_entity_without_latest_breaks_its_not_after_latest_invariant(self) -> None:
        self.assert_names(snapshot(pockets=(LEASED,), leases=(ACTIVE,)), {"GrantedNotAfterLatest"})


class ConfigControlsTest(CheckerTestCase):
    # invariant-control: ExpiryLimitPositive
    def test_an_expiry_limit_of_zero(self) -> None:
        self.assert_names(snapshot(config=config(max_consecutive_expiries=0)), {"ExpiryLimitPositive"})

    # invariant-control: PullBatchPositive
    def test_a_pull_batch_of_zero(self) -> None:
        self.assert_names(snapshot(config=config(max_pull_batch=0)), {"PullBatchPositive"})

    # invariant-control: LeaseTtlNonNegative
    def test_a_negative_lease_ttl(self) -> None:
        self.assert_names(snapshot(config=config(lease_ttl=-1)), {"LeaseTtlNonNegative"})

    # invariant-control: SupersededTtlNonNegative
    def test_a_negative_superseded_ttl(self) -> None:
        self.assert_names(snapshot(config=config(superseded_ttl=-1)), {"SupersededTtlNonNegative"})

    # invariant-control: DeadLetterTtlNonNegative
    def test_a_negative_dead_letter_ttl(self) -> None:
        self.assert_names(snapshot(config=config(dead_letter_ttl=-1)), {"DeadLetterTtlNonNegative"})


class WholeNumberConfigTest(CheckerTestCase):
    """A hand-built config value that is not a whole number breaks its field's invariant alone."""

    FIELDS = (
        ("max_consecutive_expiries", "ExpiryLimitPositive"),
        ("max_pull_batch", "PullBatchPositive"),
        ("lease_ttl", "LeaseTtlNonNegative"),
        ("superseded_ttl", "SupersededTtlNonNegative"),
        ("dead_letter_ttl", "DeadLetterTtlNonNegative"),
    )
    NOT_WHOLE = (
        (1.5, "1.5"),
        (0.5, "0.5"),
        (-0.5, "-0.5"),
        (2.0, "2.0"),
        (0.0, "0.0"),
        (True, "True"),
        (False, "False"),
        (float("inf"), "inf"),
        (float("-inf"), "-inf"),
        (float("nan"), "nan"),
        (None, "None"),
        ("5", "'5'"),
        (timedelta(seconds=1), "datetime.timedelta(seconds=1)"),
        # Integral, but no `int`; then a value that raises when compared with one.
        (Fraction(2, 1), "Fraction(2, 1)"),
        (Decimal("sNaN"), "Decimal('sNaN')"),
        # More digits than `repr` converts by default, so `repr` raises.
        (Fraction(10**4300, 3), "<unprintable Fraction>"),
        (Fraction(-(10**4300), 3), "<unprintable Fraction>"),
    )

    def test_each_value_is_named_once_on_an_empty_and_a_populated_snapshot(self) -> None:
        for state, name in ((snapshot(), "empty"), (BASE, "BASE")):
            for field, invariant in self.FIELDS:
                for value, text in self.NOT_WHOLE:
                    with self.subTest(state=name, field=field, value=text):
                        violations = check(replace(state, config=config(**{field: value})))
                        self.assertEqual(
                            [(v.invariant, v.witness) for v in violations], [(invariant, f"{field} is {text}")]
                        )

    # BASE's parked pocket has 3 expiries, past a limit of 1.5: the comparison
    # would not raise but report ExpiriesWithinLimit as well.
    def test_a_fractional_expiry_limit_is_not_compared_with_a_pockets_expiries(self) -> None:
        self.assert_names(replace(BASE, config=config(max_consecutive_expiries=1.5)), {"ExpiryLimitPositive"})

    def test_an_expiry_limit_no_int_compares_with_is_named_without_a_type_error(self) -> None:
        for limit in (None, "5"):
            with self.subTest(limit=limit):
                self.assert_names(replace(BASE, config=config(max_consecutive_expiries=limit)), {"ExpiryLimitPositive"})

    def test_two_fields_that_are_not_whole_are_both_named(self) -> None:
        state = replace(BASE, config=config(max_consecutive_expiries=None, max_pull_batch=1.5))
        self.assert_names(state, {"ExpiryLimitPositive", "PullBatchPositive"})

    def test_a_whole_number_out_of_bounds_is_shown_in_decimal(self) -> None:
        class Cap(IntEnum):
            OFF = 0

        for value, text in ((0, "0"), (-1, "-1"), (Cap.OFF, "0"), (-(10**4300), "-<14285-bit integer>")):
            with self.subTest(text=text):
                violations = check(snapshot(config=config(max_pull_batch=value)))
                self.assertEqual([v.witness for v in violations], [f"max_pull_batch is {text}"])

    def test_every_whole_number_expiry_limit_is_still_compared(self) -> None:
        cases = (
            (3, {}),
            (2, {"ExpiriesWithinLimit": 1}),
            (0, {"ExpiriesWithinLimit": 1, "ExpiryLimitPositive": 1}),
            (-1, {"ExpiriesWithinLimit": 4, "ExpiryLimitPositive": 1}),
        )
        for limit, expected in cases:
            with self.subTest(limit=limit):
                violations = check(replace(BASE, config=config(max_consecutive_expiries=limit)))
                self.assertEqual(Counter(v.invariant for v in violations), expected)


class UniquenessControlsTest(CheckerTestCase):
    # invariant-control: UniqueLeaseId
    def test_two_leases_with_one_id(self) -> None:
        twin = lease(RELEASED.id, "q", "e", LeaseStatus.RELEASED, granted_at=0, expires_at=300, ended_at=9)
        self.assert_names(replace(BASE, leases=(*BASE.leases, twin)), {"UniqueLeaseId"})

    def test_two_value_equal_leases_count_as_two(self) -> None:
        self.assert_names(replace(BASE, leases=(*BASE.leases, RELEASED)), {"UniqueLeaseId"})

    # invariant-control: LeaseIdsBelowLast
    def test_a_lease_with_id_above_last_lease_id(self) -> None:
        self.assert_names(replace(BASE, last_lease_id=RELEASED.id), {"LeaseIdsBelowLast"})

    # invariant-control: OnePocketPerKey
    def test_two_pockets_with_one_key(self) -> None:
        twin = pocket("q", PocketStatus.QUEUED, position=12)
        self.assert_names(replace(BASE, pockets=(*BASE.pockets, twin)), {"OnePocketPerKey"})

    def test_two_value_equal_pockets_count_as_two(self) -> None:
        # Value-equal twins (spec note N07): `a != b` is two members of the
        # collection, so the check must count them as two pockets. An idle
        # pocket has no position, record or lease for a second invariant to read.
        self.assert_names(replace(BASE, pockets=(*BASE.pockets, IDLE)), {"OnePocketPerKey"})

    # invariant-control: OneRecordPerKeyPerPocket
    def test_two_records_with_one_key_in_one_pocket(self) -> None:
        twin = queued("q", "x", position=12)
        self.assert_names(replace(BASE, records=(*BASE.records, twin)), {"OneRecordPerKeyPerPocket"})

    # invariant-control: OneActiveLeasePerPocket
    def test_two_active_leases_on_one_pocket(self) -> None:
        # A leased pocket with two active leases also breaks
        # LeasedHasOneActiveLease, and an unleased one UnleasedHasNoActiveLease:
        # no state breaks OneActiveLeasePerPocket alone.
        second = lease(v7(0, 3), "p", "d")
        self.assert_names(
            replace(BASE, last_lease_id=second.id, leases=(*BASE.leases, second)),
            {"OneActiveLeasePerPocket", "LeasedHasOneActiveLease"},
        )

    # The invariant is pairwise over the leases: no list of consumers is read.
    # invariant-control: OneActiveLeasePerConsumer
    def test_a_consumer_with_two_active_leases(self) -> None:
        leased = replace(QUEUED, status=PocketStatus.LEASED)
        second = lease(v7(0, 3), "q", "c")
        state = replace(
            BASE,
            last_lease_id=second.id,
            pockets=swap(BASE.pockets, QUEUED, leased),
            leases=(*BASE.leases, second),
        )
        self.assert_names(state, {"OneActiveLeasePerConsumer"})

    # invariant-control: OutstandingOnlyWhileLeased
    def test_a_held_record_in_a_queued_pocket(self) -> None:
        state = replace(BASE, records=swap(BASE.records, IN_QUEUED, held("q", "x", position=11)))
        self.assert_names(state, {"OutstandingOnlyWhileLeased"})

    # invariant-control: MarkedPocketHasNoExpiries
    def test_a_marked_record_in_a_pocket_with_expiries(self) -> None:
        counted = replace(LEASED, consecutive_expiries=1)
        self.assert_names(replace(BASE, pockets=swap(BASE.pockets, LEASED, counted)), {"MarkedPocketHasNoExpiries"})


class PositionControlsTest(CheckerTestCase):
    # invariant-control: UniquePocketPosition
    def test_two_pockets_at_one_position(self) -> None:
        moved = replace(QUEUED, position=LEASED.position)
        self.assert_names(replace(BASE, pockets=swap(BASE.pockets, QUEUED, moved)), {"UniquePocketPosition"})

    # invariant-control: UniqueRecordPosition
    def test_two_records_at_one_position(self) -> None:
        moved = replace(IN_QUEUED, position=UNSETTLED.position)
        self.assert_names(replace(BASE, records=swap(BASE.records, IN_QUEUED, moved)), {"UniqueRecordPosition"})

    # invariant-control: PocketPositionsBelowNext
    def test_a_pocket_at_next_position(self) -> None:
        for active in (QUEUED, LEASED):
            moved = replace(active, position=BASE.next_position)
            with self.subTest(status=active.status):
                self.assert_names(replace(BASE, pockets=swap(BASE.pockets, active, moved)), {"PocketPositionsBelowNext"})

    # BASE has one idle and one parked pocket; a second of each is still clean.
    def test_pockets_with_no_position_do_not_share_one(self) -> None:
        more = (pocket("i2", PocketStatus.IDLE, position=None), pocket("k2", PocketStatus.PARKED, position=None))
        self.assertEqual(check(replace(BASE, pockets=BASE.pockets + more)), ())

    # invariant-control: RecordPositionsBelowNext
    def test_a_record_at_next_position(self) -> None:
        moved = replace(IN_PARKED, position=BASE.next_position)
        self.assert_names(replace(BASE, records=swap(BASE.records, IN_PARKED, moved)), {"RecordPositionsBelowNext"})

    # invariant-control: ArrivalPositionUnoccupied
    def test_a_record_standing_at_another_records_arrival_position(self) -> None:
        assert DEFERRED.deferred_position is not None
        moved = replace(IN_QUEUED, position=DEFERRED.deferred_position)
        self.assert_names(replace(BASE, records=swap(BASE.records, IN_QUEUED, moved)), {"ArrivalPositionUnoccupied"})

    def test_a_record_deferring_to_its_own_position_is_not_a_pair(self) -> None:
        # The invariant has `a != b`, so a record is never paired with itself:
        # its own position breaks DeferredArrivedAfterHeld alone.
        own = replace(DEFERRED, deferred_position=DEFERRED.position)
        state = replace(BASE, records=swap(BASE.records, DEFERRED, own))
        self.assert_names(state, {"DeferredArrivedAfterHeld"})

    # invariant-control: UniqueArrivalPosition
    def test_two_deferred_versions_with_one_arrival_position(self) -> None:
        also = replace(UNSETTLED, rank=2, held_rank=1, deferred_position=DEFERRED.deferred_position)
        self.assert_names(replace(BASE, records=swap(BASE.records, UNSETTLED, also)), {"UniqueArrivalPosition"})

    # invariant-control: ArrivalPositionsBelowNext
    def test_an_arrival_position_at_next_position(self) -> None:
        late = replace(DEFERRED, deferred_position=BASE.next_position)
        self.assert_names(replace(BASE, records=swap(BASE.records, DEFERRED, late)), {"ArrivalPositionsBelowNext"})


class PocketPositionShapeTest(unittest.TestCase):
    """`position: Integer when status = queued | leased`."""

    def test_a_queued_or_leased_pocket_has_a_position(self) -> None:
        for status in (PocketStatus.QUEUED, PocketStatus.LEASED):
            self.assertEqual(pocket("x", status, position=0).position, 0)
            with self.subTest(status=status), self.assertRaises(ValueError):
                pocket("x", status, position=None)

    def test_an_idle_or_parked_pocket_has_none(self) -> None:
        for status in (PocketStatus.IDLE, PocketStatus.PARKED):
            self.assertIsNone(pocket("x", status, position=None).position)
            with self.subTest(status=status), self.assertRaises(ValueError):
                pocket("x", status, position=0)
