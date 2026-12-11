"""`Config` and `StartDeployment`: the five fields, their defaults, the start
bounds, and the refusal of a config that breaks one or more bounds.

`StartDeployment` requires `Queues.count = 0` and all five bounds before
creating a `Queue`; breaking any bound raises `ConfigRefused` naming every
broken bound in the specification's declared order (`StartRefusals`) and makes
no queue. `Config(...)` enforces the same bounds when built, and `start.START`
enforces them again when `Queue(...)` starts the deployment. Each refusal test
shows that the construction raised, which bounds it named, and that the
boundary value is admitted and makes a queue.
"""

import dataclasses
import unittest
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

    # scenario: S109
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
    # scenario: S108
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
        outcome = start.StartOutcome()
        with self.assertRaises(Defect):
            dispatch(start.START, start.DeploymentView(DEFAULT_CONFIG, queues_count=1), outcome, start.Start())
        self.assertIsNone(outcome.created)

    def test_a_queue_is_made_by_dispatching_start(self) -> None:
        with mock.patch("pachinko_double.queue.dispatch", wraps=dispatch) as spy:
            queue = Queue(Config(), clock=FakeClock(T0), lease_ids=SequentialLeaseIds())
        self.assertEqual(spy.call_count, 1)
        self.assertIs(spy.call_args.args[0], start.START)
        self.assertEqual(queue.snapshot().next_position, 0)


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
