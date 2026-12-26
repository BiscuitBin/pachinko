"""The injected effects: the fake clock and the sequential lease ids."""

import unittest

from pachinko_double.effects import (
    MAX_COUNTER_74,
    MAX_TS_48,
    FakeClock,
    SequentialLeaseIds,
    compose_v7,
    is_uuid_v7,
    next_uuid_v7,
)
from pachinko_double.model import HOUR, MILLISECOND, MINUTE, SECOND
from pachinko_double.rules import Defect


class TimeUnitsTest(unittest.TestCase):
    def test_durations_are_whole_milliseconds(self) -> None:
        self.assertEqual(MILLISECOND, 1)
        self.assertEqual(SECOND, 1_000)
        self.assertEqual(MINUTE, 60_000)
        self.assertEqual(HOUR, 3_600_000)


class FakeClockTest(unittest.TestCase):
    def test_it_reads_the_time_a_test_set_and_counts_each_read(self) -> None:
        clock = FakeClock(5 * SECOND)
        self.assertEqual(clock.reads, 0)
        self.assertEqual(clock.now(), 5_000)
        clock.set(7 * MINUTE)
        self.assertEqual(clock.now(), 420_000)
        self.assertEqual(clock.reads, 2)

    def test_advance_moves_it_on_by_a_duration(self) -> None:
        clock = FakeClock()
        clock.advance(1 * HOUR)
        clock.advance(1 * MILLISECOND)
        self.assertEqual(clock.now(), 3_600_001)

    def test_it_starts_at_zero(self) -> None:
        self.assertEqual(FakeClock().now(), 0)

    def test_it_does_not_advance_backwards(self) -> None:
        with self.assertRaises(ValueError):
            FakeClock().advance(-1)

    def test_setting_it_does_not_count_as_a_read(self) -> None:
        clock = FakeClock()
        clock.set(3)
        clock.advance(4)
        self.assertEqual(clock.reads, 0)


class SequentialLeaseIdsTest(unittest.TestCase):
    def test_it_draws_the_same_rising_v7_ids_every_time(self) -> None:
        first, second = SequentialLeaseIds(), SequentialLeaseIds()
        drawn: list[int] = []
        last = 0
        for _ in range(3):
            last = first.next_id(10, last)
            drawn.append(last)
        self.assertEqual(drawn, [compose_v7(10, 0), compose_v7(10, 1), compose_v7(10, 2)])
        self.assertTrue(all(is_uuid_v7(item) for item in drawn))
        replay, last = [], 0
        for _ in range(3):
            last = second.next_id(10, last)
            replay.append(last)
        self.assertEqual(replay, drawn)
        self.assertEqual(first.drawn, 3)

    def test_same_and_earlier_now_keep_rising_and_rollover_steps_one_ms(self) -> None:
        a = next_uuid_v7(100, 0)
        b = next_uuid_v7(100, a)
        c = next_uuid_v7(50, b)
        self.assertEqual((a, b, c), (compose_v7(100, 0), compose_v7(100, 1), compose_v7(100, 2)))
        d = next_uuid_v7(200, c)
        self.assertEqual(d, compose_v7(200, 0))
        stepped = next_uuid_v7(100, compose_v7(100, MAX_COUNTER_74))
        self.assertEqual(stepped, compose_v7(101, 0))

    def test_non_canonical_last_produces_the_smallest_v7_above_it(self) -> None:
        ts = 500
        # var = 0b11 with rand_a < 0xfff carries across variant into rand_a + 1
        var3_low = (ts << 80) | (7 << 76) | (1 << 64) | (3 << 62)
        self.assertEqual(next_uuid_v7(ts, var3_low), compose_v7(ts, 2 << 62))
        # var = 0b11 with rand_a = 0xfff has no v7 at ts -> steps to ts + 1
        var3_max = (ts << 80) | (7 << 76) | (0xFFF << 64) | (3 << 62)
        self.assertEqual(next_uuid_v7(ts, var3_max), compose_v7(ts + 1, 0))
        # ver < 7 at ts -> smallest v7 at ts
        ver4 = (ts << 80) | (4 << 76) | (2 << 62) | 99
        self.assertEqual(next_uuid_v7(ts, ver4), compose_v7(ts, 0))
        # ver > 7 at ts -> steps to ts + 1
        ver8 = (ts << 80) | (8 << 76)
        self.assertEqual(next_uuid_v7(ts, ver8), compose_v7(ts + 1, 0))
        # var < 2 at ts -> sets var = 2 at same rand_a, rand_b = 0
        var1 = (ts << 80) | (7 << 76) | (5 << 64) | (1 << 62) | 77
        self.assertEqual(next_uuid_v7(ts, var1), compose_v7(ts, 5 << 62))

    def test_out_of_range_timestamp_and_exhaustion_raise_defect(self) -> None:
        for bad_now in (-1, MAX_TS_48 + 1):
            with self.subTest(now=bad_now), self.assertRaises(Defect):
                next_uuid_v7(bad_now, 0)
        self.assertEqual(next_uuid_v7(MAX_TS_48, 0), compose_v7(MAX_TS_48, 0))
        with self.assertRaises(Defect):
            next_uuid_v7(MAX_TS_48, compose_v7(MAX_TS_48, MAX_COUNTER_74))
        with self.assertRaises(Defect):
            next_uuid_v7(MAX_TS_48, (1 << 128) - 1)
        self.assertFalse(is_uuid_v7(-1))
        self.assertFalse(is_uuid_v7(1 << 128))
