"""The checker of the recorded history finds each kind of fault. Needs no program."""

import unittest

from history import Publish, Pull, Release, Settle, faults

GOOD_PUBLISHES = [
    Publish("p", "k", 1, "one", "created"),
    Publish("p", "k", 2, "two", "superseded"),
]
GOOD_PULLS = [
    Pull("lease-1", "p", "alice", 0.0, 1.0, (("k", 1, "one"),)),
    Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 2, "two"),)),
]
GOOD_SETTLES = [Settle("lease-1", "p", "k"), Settle("lease-2", "p", "k")]
GOOD_RELEASES = [Release("lease-1", 2.0), Release("lease-2", 5.0)]


class History(unittest.TestCase):
    def assert_fault(
        self,
        words: str,
        pulls: list[Pull] = GOOD_PULLS,
        settles: list[Settle] = GOOD_SETTLES,
        releases: list[Release] = GOOD_RELEASES,
        publishes: list[Publish] = GOOD_PUBLISHES,
    ) -> None:
        found = faults(pulls, settles, releases, publishes)
        self.assertTrue(any(words in fault for fault in found), found)

    def test_a_good_run_has_no_fault(self) -> None:
        self.assertEqual(faults(GOOD_PULLS, GOOD_SETTLES, GOOD_RELEASES, GOOD_PUBLISHES), [])

    def test_an_unsettled_version_may_go_out_again(self) -> None:
        pulls = [
            Pull("lease-1", "p", "alice", 0.0, 1.0, (("k", 2, "two"),)),
            Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 2, "two"),)),
        ]
        self.assertEqual(faults(pulls, GOOD_SETTLES[1:], GOOD_RELEASES, GOOD_PUBLISHES), [])

    def test_two_live_leases_on_one_pocket(self) -> None:
        self.assert_fault("pocket p has two live leases", releases=[Release("lease-1", 4.5)])

    def test_two_live_leases_of_one_consumer(self) -> None:
        pulls = [
            Pull("lease-1", "p", "alice", 0.0, 1.0, (("k", 1, "one"),)),
            Pull("lease-2", "q", "alice", 1.5, 1.7, ()),
        ]
        self.assert_fault("consumer alice has two live leases", pulls=pulls)

    def test_a_lower_id_for_a_later_lease(self) -> None:
        pulls = [
            Pull("lease-9", "p", "alice", 0.0, 1.0, (("k", 1, "one"),)),
            Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 2, "two"),)),
        ]
        self.assert_fault("granted before one with a lower id", pulls=pulls)

    def test_one_id_for_two_pockets(self) -> None:
        pulls = [GOOD_PULLS[0], Pull("lease-1", "q", "alice", 1.0, 1.5, ())]
        self.assert_fault("more than one owner", pulls=pulls)

    def test_a_falling_rank(self) -> None:
        pulls = [
            Pull("lease-1", "p", "alice", 0.0, 1.0, (("k", 2, "two"),)),
            Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 1, "one"),)),
        ]
        self.assert_fault("went out at rank 1 after 2", pulls=pulls)

    def test_a_settled_version_goes_out_again(self) -> None:
        pulls = [GOOD_PULLS[0], Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 1, "one"),))]
        self.assert_fault("after it was settled", pulls=pulls)

    def test_a_key_twice_under_one_lease(self) -> None:
        pulls = [*GOOD_PULLS, Pull("lease-2", "p", "bob", 4.1, 4.2, (("k", 2, "two"),))]
        self.assert_fault("twice under lease lease-2", pulls=pulls)

    def test_a_payload_that_nobody_stored(self) -> None:
        pulls = [GOOD_PULLS[0], Pull("lease-2", "p", "bob", 3.0, 4.0, (("k", 2, "other"),))]
        self.assert_fault("payload that was not stored", pulls=pulls)

    def test_a_version_that_never_went_out(self) -> None:
        self.assert_fault(
            "p/k: rank 2 was published and never settled",
            pulls=GOOD_PULLS[:1],
            settles=GOOD_SETTLES[:1],
            releases=GOOD_RELEASES[:1],
        )

    def test_a_rank_stored_twice(self) -> None:
        self.assert_fault("stored 2 times", publishes=[*GOOD_PUBLISHES, GOOD_PUBLISHES[1]])

    def test_a_pocket_created_twice(self) -> None:
        publishes = [*GOOD_PUBLISHES, Publish("p", "j", 1, "one", "created")]
        self.assert_fault("created 2 times", publishes=publishes)


if __name__ == "__main__":
    unittest.main()
