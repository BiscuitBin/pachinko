"""`Config` and `StartDeployment`: the five fields, their defaults, the start
bounds, and the refusal of a config that breaks one or more bounds.

`StartDeployment` requires `Queues.count = 0` and all five bounds before
creating a `Queue`; breaking any bound raises `ConfigRefused` naming every
broken bound in the specification's declared order (`StartRefusals`) and makes
no queue. `Config(...)` enforces the same bounds when built, and `start.START`
enforces them again when `Queue(...)` starts the deployment. Each refusal test
shows that the construction raised, which bounds it named, and that the
boundary value is admitted and makes a queue.

Every field is a whole number, an `int` that is not a `bool`: any other value
breaks its field's bound, and the refusal's message names the field and the value
too (`WholeNumberTest`, spec notes N01 and N09).
"""

import dataclasses
import unittest
from datetime import timedelta
from decimal import Decimal
from enum import IntEnum
from fractions import Fraction
from unittest import mock

from pachinko_double import start
from pachinko_double.config import Config
from pachinko_double.effects import FakeClock, SequentialLeaseIds
from pachinko_double.invariants import check
from pachinko_double.model import HOUR, MINUTE, SECOND
from pachinko_double.queue import Queue
from pachinko_double.refusals import ConfigRefused
from pachinko_double.rules import Defect, dispatch

from .fixtures import DEFAULT_CONFIG, T0, config, new_queue


class ConfigRefusalTest(unittest.TestCase):
    def assert_refused(self, invariant: str, **fields: int) -> None:
        with self.assertRaises(ConfigRefused) as raised:
            Config(**fields)
        self.assertEqual(raised.exception.invariants, (invariant,))

    # scenario: S003
    def test_a_zero_expiry_limit_is_refused(self) -> None:
        self.assert_refused("ExpiryLimitPositive", max_consecutive_expiries=0)
        self.assert_refused("ExpiryLimitPositive", max_consecutive_expiries=-1)
        queue, _, _ = new_queue(Config(max_consecutive_expiries=1))
        self.assertEqual(queue.snapshot().config.max_consecutive_expiries, 1)

    # scenario: S004
    def test_a_zero_pull_batch_is_refused(self) -> None:
        self.assert_refused("PullBatchPositive", max_pull_batch=0)
        self.assert_refused("PullBatchPositive", max_pull_batch=-1)
        queue, _, _ = new_queue(Config(max_pull_batch=1))
        self.assertEqual(queue.snapshot().config.max_pull_batch, 1)

    # Per Q2 (T47): the Rust library excludes negative TTLs by type, while the
    # service CLI and the double refuse them with ConfigRefused at start.
    # scenario: S005
    def test_negative_ttls_are_refused(self) -> None:
        cases = {
            "lease_ttl": "LeaseTtlNonNegative",
            "superseded_ttl": "SupersededTtlNonNegative",
            "dead_letter_ttl": "DeadLetterTtlNonNegative",
        }
        for field, invariant in cases.items():
            with self.subTest(field=field):
                self.assert_refused(invariant, **{field: -1 * SECOND})
                queue, _, _ = new_queue(Config(**{field: 0}))
                self.assertEqual(getattr(queue.snapshot().config, field), 0)

    # scenario: S114
    def test_a_config_that_breaks_several_invariants_names_each(self) -> None:
        with self.assertRaises(ConfigRefused) as raised:
            Config(max_pull_batch=0, lease_ttl=-1, max_consecutive_expiries=0)
        self.assertEqual(
            raised.exception.invariants, ("ExpiryLimitPositive", "PullBatchPositive", "LeaseTtlNonNegative")
        )
        with self.assertRaises(ConfigRefused) as all_five:
            Config(
                lease_ttl=-1,
                max_consecutive_expiries=0,
                max_pull_batch=0,
                superseded_ttl=-1,
                dead_letter_ttl=-1,
            )
        self.assertEqual(
            all_five.exception.invariants,
            (
                "ExpiryLimitPositive",
                "PullBatchPositive",
                "LeaseTtlNonNegative",
                "SupersededTtlNonNegative",
                "DeadLetterTtlNonNegative",
            ),
        )


class StartDeploymentTest(unittest.TestCase):
    # scenario: S113
    def test_start_at_all_five_boundary_values_creates_the_queue_without_reading_the_clock(self) -> None:
        clock = FakeClock(T0)
        lease_ids = SequentialLeaseIds()
        boundary = Config(
            max_consecutive_expiries=1,
            max_pull_batch=1,
            lease_ttl=0,
            superseded_ttl=0,
            dead_letter_ttl=0,
        )
        queue = Queue(boundary, clock=clock, lease_ids=lease_ids)
        state = queue.snapshot()
        self.assertEqual(state.next_position, 0)
        self.assertEqual(state.last_lease_id, 0)
        self.assertIsNone(state.latest)
        self.assertEqual(clock.reads, 0)
        self.assertEqual(lease_ids.drawn, 0)
        self.assertEqual(check(state), ())

    def test_start_table_creates_a_queue_and_answers_nothing(self) -> None:
        outcome = start.StartOutcome()
        fired = dispatch(start.START, start.DeploymentView(DEFAULT_CONFIG, queues_count=0), outcome, start.Start())
        self.assertEqual(fired, "StartDeployment")
        self.assertEqual(outcome.created, start.CreatedQueue(next_position=0, latest=None, last_lease_id=0))

    def test_start_table_refuses_each_bound_broken_alone(self) -> None:
        cases = [
            ("ExpiryLimitPositive", config(max_consecutive_expiries=0)),
            ("PullBatchPositive", config(max_pull_batch=0)),
            ("LeaseTtlNonNegative", config(lease_ttl=-1)),
            ("SupersededTtlNonNegative", config(superseded_ttl=-1)),
            ("DeadLetterTtlNonNegative", config(dead_letter_ttl=-1)),
        ]
        for bound, bad in cases:
            with self.subTest(bound=bound):
                outcome = start.StartOutcome()
                with self.assertRaises(ConfigRefused) as raised:
                    dispatch(start.START, start.DeploymentView(bad, queues_count=0), outcome, start.Start())
                self.assertEqual(raised.exception.invariants, (bound,))
                self.assertIsNone(outcome.created)

    def test_start_table_refuses_bad_config_without_creating_a_queue(self) -> None:
        outcome = start.StartOutcome()
        bad = config(max_pull_batch=0, dead_letter_ttl=-1)
        with self.assertRaises(ConfigRefused) as raised:
            dispatch(start.START, start.DeploymentView(bad, queues_count=0), outcome, start.Start())
        self.assertEqual(raised.exception.invariants, ("PullBatchPositive", "DeadLetterTtlNonNegative"))
        self.assertIsNone(outcome.created)

    def test_start_table_rejects_a_second_start_without_a_named_refusal(self) -> None:
        for values in (DEFAULT_CONFIG, config(max_pull_batch=0), config(max_pull_batch=1.5)):
            with self.subTest(max_pull_batch=values.max_pull_batch):
                outcome = start.StartOutcome()
                with self.assertRaises(Defect):
                    dispatch(start.START, start.DeploymentView(values, queues_count=1), outcome, start.Start())
                self.assertIsNone(outcome.created)

    def test_a_queue_is_made_by_dispatching_start(self) -> None:
        with mock.patch("pachinko_double.queue.dispatch", wraps=dispatch) as spy:
            queue = Queue(Config(), clock=FakeClock(T0), lease_ids=SequentialLeaseIds())
        self.assertEqual(spy.call_count, 1)
        self.assertIs(spy.call_args.args[0], start.START)
        self.assertEqual(queue.snapshot().next_position, 0)


class WholeNumberTest(unittest.TestCase):
    """A value that is not a whole number is refused by `Config(...)` and `start.START` alike."""

    # Each field's bound and its boundary value, in the specification's declared order.
    FIELDS = (
        ("max_consecutive_expiries", "ExpiryLimitPositive", 1),
        ("max_pull_batch", "PullBatchPositive", 1),
        ("lease_ttl", "LeaseTtlNonNegative", 0),
        ("superseded_ttl", "SupersededTtlNonNegative", 0),
        ("dead_letter_ttl", "DeadLetterTtlNonNegative", 0),
    )
    # Each value with the text the message gives it.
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

    def assert_refused(self, message: str, invariants: tuple[str, ...], **fields: object) -> None:
        with self.assertRaises(ConfigRefused) as made:
            Config(**fields)
        outcome = start.StartOutcome()
        view = start.DeploymentView(config(**fields), queues_count=0)
        with self.assertRaises(ConfigRefused) as started:
            dispatch(start.START, view, outcome, start.Start())
        self.assertIsNone(outcome.created)
        for raised in (made, started):
            self.assertEqual(str(raised.exception), message)
            self.assertEqual(raised.exception.invariants, invariants)
            public = {name for name in dir(raised.exception) if not name.startswith("_")}
            self.assertEqual(public - set(dir(Exception)), {"invariants"})

    def test_every_field_refuses_every_value_that_is_not_a_whole_number(self) -> None:
        for field, invariant, _ in self.FIELDS:
            for value, text in self.NOT_WHOLE:
                with self.subTest(field=field, value=text):
                    self.assert_refused(
                        f"the config breaks {invariant} ({field} is {text}, not a whole number)",
                        (invariant,),
                        **{field: value},
                    )

    def test_every_field_admits_its_boundary_int_unconverted(self) -> None:
        for field, _, boundary in self.FIELDS:
            with self.subTest(field=field):
                queue, _, _ = new_queue(Config(**{field: boundary}))
                admitted = getattr(queue.snapshot().config, field)
                self.assertEqual(admitted, boundary)
                self.assertIs(type(admitted), int)

    def test_every_field_admits_an_int_past_64_bits_and_an_int_subclass_unconverted(self) -> None:
        class Setting(IntEnum):
            TWO = 2

        for field, _, _ in self.FIELDS:
            for value in (2**63, Setting.TWO):
                with self.subTest(field=field, value=value):
                    queue, _, _ = new_queue(Config(**{field: value}))
                    self.assertIs(getattr(queue.snapshot().config, field), value)

    def test_a_fraction_is_named_with_its_field(self) -> None:
        self.assert_refused(
            "the config breaks PullBatchPositive (max_pull_batch is 1.5, not a whole number)",
            ("PullBatchPositive",),
            max_pull_batch=1.5,
        )

    def test_a_string_is_named_by_its_repr(self) -> None:
        self.assert_refused(
            "the config breaks SupersededTtlNonNegative (superseded_ttl is '5', not a whole number)",
            ("SupersededTtlNonNegative",),
            superseded_ttl="5",
        )

    def test_two_values_are_named_in_declared_order(self) -> None:
        self.assert_refused(
            "the config breaks PullBatchPositive, LeaseTtlNonNegative "
            "(max_pull_batch is 1.5, not a whole number; lease_ttl is True, not a whole number)",
            ("PullBatchPositive", "LeaseTtlNonNegative"),
            lease_ttl=True,
            max_pull_batch=1.5,
        )

    def test_a_whole_number_out_of_bounds_is_named_by_its_bound_alone_beside_two_that_are_not_whole(self) -> None:
        self.assert_refused(
            "the config breaks ExpiryLimitPositive, PullBatchPositive, DeadLetterTtlNonNegative "
            "(max_pull_batch is None, not a whole number; dead_letter_ttl is 0.5, not a whole number)",
            ("ExpiryLimitPositive", "PullBatchPositive", "DeadLetterTtlNonNegative"),
            max_consecutive_expiries=0,
            max_pull_batch=None,
            dead_letter_ttl=0.5,
        )

    def test_all_five_fields_are_named_in_declared_order_whichever_way_each_breaks(self) -> None:
        self.assert_refused(
            "the config breaks ExpiryLimitPositive, PullBatchPositive, LeaseTtlNonNegative, "
            "SupersededTtlNonNegative, DeadLetterTtlNonNegative (max_consecutive_expiries is 1.5, not a whole number; "
            "max_pull_batch is None, not a whole number; lease_ttl is 0.5, not a whole number; "
            "dead_letter_ttl is True, not a whole number)",
            (
                "ExpiryLimitPositive",
                "PullBatchPositive",
                "LeaseTtlNonNegative",
                "SupersededTtlNonNegative",
                "DeadLetterTtlNonNegative",
            ),
            dead_letter_ttl=True,
            superseded_ttl=-1,
            lease_ttl=0.5,
            max_pull_batch=None,
            max_consecutive_expiries=1.5,
        )

    def test_a_whole_number_out_of_bounds_keeps_the_message_without_a_value(self) -> None:
        self.assert_refused("the config breaks PullBatchPositive", ("PullBatchPositive",), max_pull_batch=0)
        self.assert_refused(
            "the config breaks ExpiryLimitPositive, PullBatchPositive",
            ("ExpiryLimitPositive", "PullBatchPositive"),
            max_pull_batch=0,
            max_consecutive_expiries=0,
        )


class ConfigTest(unittest.TestCase):
    def test_the_defaults_are_the_specifications(self) -> None:
        cfg = Config()
        self.assertEqual(cfg.lease_ttl, 5 * MINUTE)
        self.assertEqual(cfg.max_consecutive_expiries, 3)
        self.assertEqual(cfg.max_pull_batch, 100)
        self.assertEqual(cfg.superseded_ttl, 12 * HOUR)
        self.assertEqual(cfg.dead_letter_ttl, 12 * HOUR)

    def test_it_holds_exactly_the_five_fields(self) -> None:
        self.assertEqual(
            [field.name for field in dataclasses.fields(Config)],
            ["lease_ttl", "max_consecutive_expiries", "max_pull_batch", "superseded_ttl", "dead_letter_ttl"],
        )

    def test_it_is_immutable(self) -> None:
        with self.assertRaises(dataclasses.FrozenInstanceError):
            Config().lease_ttl = 0
