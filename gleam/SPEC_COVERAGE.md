# Which tests show the specification

Each rule, guarantee and invariant of
[`docs/specs/pachinko.allium`](../docs/specs/pachinko.allium) has one row here, with the
tests that show it.

**What the check proves, and what it does not.** `just gleam-spec-coverage` fails when a
name has no row, when a row names something that the specification does not have, or when a
cited test does not exist or does not run. It cannot tell whether a cited test shows the
rule. That stays a question for the one who reviews a change.

- `board_test.renew_test` is a function in a module under `gleam/test/`. `just gleam-test`
  runs it.
- `Life.test_lease_ids_rise` is a method of a class under `gleam/blackbox/`, which drives the
  started service over HTTP. `just gleam-blackbox` runs it.

Beside the tests in its row, each rule but the three of the start is also compared with a
second, simpler board in 1,000 runs of random commands:
`board_property_test.any_commands_follow_the_specification_test`. After every command it
checks the invariants that cite it below.
`board_property_test.broken_invariants_names_what_is_broken_test` shows that this check can
fail, one invariant at a time.

"O" numbers are [rulings of the Oracle](../.scratch/gleam-service/ORACLE.md), which are not
the maintainer's.

## Rules

| Name | Tests | Note |
| --- | --- | --- |
| `StartDeployment` | `board_test.start_deployment_and_start_lease_facility_test`, `board_test.the_lowest_bounds_start_test`, `Starts.test_the_least_values` | |
| `StartLeaseFacility` | `board_test.start_deployment_and_start_lease_facility_test` | |
| `RefuseStartInvalidConfig` | `board_test.refuse_start_invalid_config_test`, `StartFailures.test_values_that_the_specification_refuses`, `StartFailures.test_all_broken_bounds_are_listed_in_order` | |
| `PublishIntoNewPocket` | `board_test.publish_into_new_pocket_test`, `Routes.test_put_answers_each_outcome` | |
| `PublishShedsNothing` | `board_test.publish_sheds_nothing_test`, `board_test.only_an_accepted_version_revives_a_parked_pocket_test`, `Routes.test_put_answers_each_outcome`, `Routes.test_a_publish_over_a_held_record_answers_superseded` | |
| `PublishShedsVersion` | `board_test.publish_sheds_version_test`, `board_test.only_an_accepted_version_revives_a_parked_pocket_test`, `pocket_test.publish_revives_parked_pocket_with_a_supersede_test`, `Routes.test_put_answers_each_outcome` | |
| `RefusePublishRankOutOfRange` | `board_test.publish_refusals_in_order_test`, `Fields.test_rank_forms_that_are_refused` | |
| `RefusePublishInvalidRecordName` | `board_test.publish_refusals_in_order_test`, `Fields.test_names_that_break_a_rule` | |
| `RefusePublishEqualRank` | `board_test.publish_refusals_in_order_test`, `board_test.a_remembered_rank_judges_a_publish_test`, `Routes.test_put_refuses_an_equal_rank_whatever_the_payload`, `Routes.test_a_key_that_left_is_judged_by_its_remembered_rank` | |
| `PullWithinLease` | `board_test.pull_within_lease_test`, `Routes.test_a_limit_below_one_in_a_lease_extends_it`, `Routes.test_pull_is_capped_and_get_lease_is_not` | |
| `PullClaimsFrontPocket` | `board_test.pull_claims_front_pocket_test`, `board_test.lease_expiry_keeps_place_test`, `Routes.test_pull_answers_a_batch_and_get_lease_shows_it`, `Routes.test_pull_is_capped_and_get_lease_is_not` | |
| `PullFindsNoPocket` | `board_test.pull_finds_no_pocket_test`, `Routes.test_pull_without_a_queued_pocket` | |
| `PullClaimsNothing` | `board_test.pull_claims_nothing_test`, `Routes.test_a_limit_below_one_claims_nothing` | |
| `AckMarksRecord` | `board_test.ack_and_nack_mark_a_record_test`, `board_test.a_mark_sets_the_lapses_to_zero_test`, `Routes.test_ack_nack_and_renew_answer_when_the_lease_ends` | |
| `RefuseAckLeaseNotActive` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_lease_that_ended_or_never_was` | |
| `RefuseAckLeaseNotYours` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_the_lease_of_another_consumer` | |
| `RefuseAckWrongPocket` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_record_that_the_lease_does_not_hold` | |
| `RefuseAckNotHeld` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_record_that_the_lease_does_not_hold` | |
| `RefuseAckMarkConflict` | `board_test.ack_and_nack_mark_a_record_test`, `Routes.test_repeating_a_mark_succeeds_and_changing_it_does_not` | |
| `NackMarksRecord` | `board_test.ack_and_nack_mark_a_record_test`, `board_test.a_mark_sets_the_lapses_to_zero_test`, `board_test.held_nack_not_after_latest_test`, `Routes.test_ack_nack_and_renew_answer_when_the_lease_ends` | |
| `RefuseNackLeaseNotActive` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_lease_that_ended_or_never_was` | |
| `RefuseNackLeaseNotYours` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_the_lease_of_another_consumer` | |
| `RefuseNackWrongPocket` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_record_that_the_lease_does_not_hold` | |
| `RefuseNackNotHeld` | `board_test.ack_and_nack_refusals_in_order_test`, `Routes.test_a_record_that_the_lease_does_not_hold` | |
| `RefuseNackMarkConflict` | `board_test.ack_and_nack_mark_a_record_test`, `Routes.test_repeating_a_mark_succeeds_and_changing_it_does_not` | |
| `Renew` | `board_test.renew_test`, `LeaseExtensions.test_pull_ack_nack_and_renew_keep_a_lease_alive` | |
| `RefuseRenewLeaseNotActive` | `board_test.renew_and_release_refusals_in_order_test`, `Routes.test_a_lease_that_ended_or_never_was` | |
| `RefuseRenewLeaseNotYours` | `board_test.renew_and_release_refusals_in_order_test`, `Routes.test_the_lease_of_another_consumer` | |
| `ReleaseEndsLease` | `board_test.release_ends_lease_test`, `board_test.every_drop_is_visible_test`, `Routes.test_release_answers_queued_or_idle_and_the_ended_lease` | |
| `RefuseReleaseLeaseNotActive` | `board_test.renew_and_release_refusals_in_order_test`, `Routes.test_a_lease_that_ended_or_never_was` | |
| `RefuseReleaseLeaseNotYours` | `board_test.renew_and_release_refusals_in_order_test`, `Routes.test_the_lease_of_another_consumer` | |
| `LeaseLapses` | `board_test.lease_lapses_at_its_expiry_and_not_before_test`, `board_test.a_late_tick_ends_a_lease_at_its_own_time_test`, `Lapses.test_an_unsettled_record_comes_back_at_once_and_at_the_front` | |
| `LeaseExpiryParksPocket` | `board_test.lease_expiry_parks_pocket_test`, `board_test.lease_expiry_parks_an_empty_pocket_test`, `Parking.test_a_parked_pocket_waits_for_a_publish_that_adds_or_raises` | |
| `LeaseExpiryKeepsPlace` | `board_test.lease_expiry_keeps_place_test`, `Lapses.test_an_unsettled_record_comes_back_at_once_and_at_the_front` | |
| `KeepShedVersions` | `board_test.every_drop_is_visible_test`, `board_test.a_dead_letter_keeps_its_consumer_and_trace_test` | |
| `TickMovesTimeOn` | `board_test.tick_moves_time_on_test`, `board_test.time_never_decreases_test` | |
| `DiscardDecays` | `board_test.discard_decays_test` | |
| `DeadLetterDecays` | `board_test.dead_letter_decays_test` | |

## Guarantees

| Name | Tests | Note |
| --- | --- | --- |
| `NeverRefusedForCapacity` | `board_test.never_refused_for_capacity_test`, `StandingBoard.test_requests_wait_and_none_is_refused_for_their_number`, `Life.test_a_pocket_remembers_the_rank_of_every_key_that_left` | Partly: no space is reclaimed before an entry decays (O9) |
| `EveryDropIsVisible` | `board_test.every_drop_is_visible_test`, `board_test.publish_sheds_version_test`, `board_test.oldest_slot_newest_payload_test`, `board_test.a_dead_letter_keeps_its_consumer_and_trace_test` | |
| `OldestSlotNewestPayload` | `board_test.oldest_slot_newest_payload_test`, `board_test.a_newer_version_inherits_no_trace_from_a_held_one_test`, `Life.test_a_superseded_record_keeps_its_place`, `Life.test_a_newer_version_waits_at_the_place_of_the_first_arrival`, `Lapses.test_a_trace_context_stays_with_its_version` | |
| `ConsumerIdAcceptedOnFirstUse` | `board_test.consumer_id_accepted_on_first_use_test`, `board_test.ack_and_nack_refusals_in_order_test`, `Fields.test_consumer_ids_of_every_kind`, `Routes.test_consumers_that_share_an_id_share_its_lease` | |
| `ExclusivePocket` | `board_test.exclusive_pocket_test`, `Life.test_a_held_pocket_goes_to_nobody_else`, `Consumers.test_several_consumers_and_publishers_at_once` | |
| `ActionsNameTheirLease` | `board_test.actions_name_their_lease_test`, `Routes.test_a_lease_that_ended_or_never_was` | |
| `LeaseIdsNeverReused` | `board_test.lease_ids_never_reused_test`, `lease_id_test.lease_ids_never_reused_property_test`, `owner_test.lease_ids_go_on_rising_after_a_restart_test`, `Restarts.test_lease_ids_rise_over_many_leases_and_a_crash` | Within one run of the program (O15) |
| `OldestFirst` | `board_test.oldest_first_test`, `board_test.pull_within_lease_test`, `board_test.pull_claims_nothing_test`, `Routes.test_pull_hands_out_no_more_than_the_limit`, `Routes.test_pull_is_capped_and_get_lease_is_not`, `Routes.test_a_limit_below_one_claims_nothing`, `Routes.test_a_limit_below_one_in_a_lease_extends_it` | |
| `HeldRecordsOldestFirst` | `board_test.held_records_oldest_first_test`, `board_test.every_drop_is_visible_test` | |
| `OneVisitPerKeyPerLease` | `board_test.one_visit_per_key_per_lease_test`, `Life.test_the_whole_life_of_a_record` | |
| `StrictlyIncreasingKeyRanks` | `board_test.strictly_increasing_key_ranks_test`, `Consumers.test_several_consumers_and_publishers_at_once` | |
| `HeldSetStableUntilLeaseEnds` | `board_test.held_set_stable_until_lease_ends_test`, `board_test.a_newer_version_inherits_no_trace_from_a_held_one_test`, `Life.test_the_held_set_does_not_change_under_the_consumer` | |
| `MarksStandHoweverLeaseEnds` | `board_test.marks_stand_however_lease_ends_test`, `board_test.ack_and_nack_mark_a_record_test`, `Life.test_each_mark_decides_what_a_release_leaves`, `Lapses.test_marks_and_newer_versions_stand_after_a_lapse` | |
| `NothingLostWhileHeld` | `board_test.nothing_lost_while_held_test`, `board_test.every_drop_is_visible_test`, `board_test.publish_sheds_version_test`, `Consumers.test_several_consumers_and_publishers_at_once` | |
| `ExpiryRecoversWithinTtl` | `board_test.expiry_recovers_within_ttl_test`, `board_test.lease_expiry_keeps_place_test`, `board_test.lease_expiry_parks_an_empty_pocket_test`, `LeaseExtensions.test_refused_actions_do_not_keep_a_lease_alive`, `Lapses.test_marks_and_newer_versions_stand_after_a_lapse` | |
| `TimeNeverDecreases` | `board_test.time_never_decreases_test`, `owner_test.the_clock_ignores_a_step_of_the_wall_clock_test`, `board_test.ack_and_nack_refusals_in_order_test` | |
| `TickDrains` | `board_test.tick_drains_test`, `owner_test.a_tick_goes_before_a_command_that_waits_test`, `board_test.tick_reports_leases_and_counts_test`, `SlowTicks.test_one_tick_lapses_every_lease_that_is_due` | |
| `TickAppliesInOrder` | `board_test.tick_applies_in_order_test`, `board_test.lapses_shed_in_their_order_test`, `board_test.a_shed_queue_decays_in_order_test` | The order of the two kinds of decay shows nowhere, because neither changes the other |
| `TickReportsLeasesAndCounts` | `board_test.tick_reports_leases_and_counts_test` | |
| `IndexMatchesPositions` | `board_test.index_matches_positions_test`, `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `KeptPlacesKeepTheOrder` | `board_test.kept_places_keep_the_order_test`, `Lapses.test_two_lapsed_pockets_keep_their_order_whichever_lapses_first` | |

## Invariants

| Name | Tests | Note |
| --- | --- | --- |
| `ExpiryLimitPositive` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `PullBatchPositive` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `LeaseTtlNonNegative` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DiscardTtlNonNegative` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DeadLetterTtlNonNegative` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `UniqueLeaseId` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `LeaseIdsBelowLast` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `OnePocketPerKey` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `PocketKeyValid` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `HeldRecordNameValid` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `HeldRecordRankInRange` | `board_property_test.any_commands_follow_the_specification_test`, `pocket_test.broken_invariant_names_what_is_broken_test` | |
| `OneActiveLeasePerPocket` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `OneActiveLeasePerConsumer` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `LeasedPocketIsHeld` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `OutstandingOnlyWhileLeased` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `OneCountPerLapsedPocket` | `board_test.lease_expiry_keeps_place_test` | One value for each key of a dictionary |
| `MarkedPocketHasNoExpiries` | `board_test.a_mark_sets_the_lapses_to_zero_test`, `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `UniquePocketPosition` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `PocketPositionsBelowNext` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `GrantedNotAfterLatest` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `EndedNotAfterLatest` | `board_test.every_drop_is_visible_test`, `board_test.time_never_decreases_test` | No ended lease is kept; its end shows in what it sheds |
| `ShedNotAfterLatest` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `HeldNackNotAfterLatest` | `board_test.held_nack_not_after_latest_test`, `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DeadLetterNackNotAfterLatest` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |

## Invariants of one entity

| Name | Tests | Note |
| --- | --- | --- |
| `InLineHasPosition` | `board_property_test.any_commands_follow_the_specification_test`, `pocket_test.broken_invariant_names_what_is_broken_test` | |
| `OnlyInLineHasPosition` | `board_property_test.any_commands_follow_the_specification_test`, `pocket_test.broken_invariant_names_what_is_broken_test` | |
| `HeldOnlyHasHeldRecords` | `board_property_test.any_commands_follow_the_specification_test` | |
| `OneHeldEntryPerKey` | `board_property_test.any_commands_follow_the_specification_test`, `pocket_test.broken_invariant_names_what_is_broken_test` | |
| `LapsedPocketIsQueued` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `LapsedBelowLimit` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DiscardNeverNacked` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DiscardRecordNameValid` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DiscardRankInRange` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `ShedBeforeExpiry` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DeadLetterRecordNameValid` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `DeadLetterRankInRange` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `NackedBeforeExpiry` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `ExpiriesWithinLimit` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `GrantedBeforeExpiry` | `board_property_test.any_commands_follow_the_specification_test`, `board_property_test.broken_invariants_names_what_is_broken_test` | |
| `EndedAfterGrant` | `board_test.every_drop_is_visible_test`, `board_test.time_never_decreases_test` | No ended lease is kept; its end shows in what it sheds |

## Contracts between the board and its pockets

| Name | Tests | Note |
| --- | --- | --- |
| `PocketWork.CreateResult` | `pocket_test.create_pocket_test`, `pocket_test.create_pocket_record_arrival_test`, `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.PublishResult` | `pocket_test.publish_new_key_in_line_test`, `pocket_test.supersede_queued_record_keeps_its_place_test`, `pocket_test.defer_behind_held_version_test`, `pocket_test.drop_stale_publish_test`, `pocket_test.refuse_publish_equal_rank_test`, `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.PullResult` | `pocket_test.pull_opens_hold_test`, `pocket_test.pull_adds_to_hold_test`, `pocket_test.pull_finds_nothing_with_a_limit_below_one_test`, `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.AckAndNackResult` | `pocket_test.ack_marks_record_and_repeats_test`, `pocket_test.nack_marks_record_and_keeps_the_first_note_test`, `pocket_test.refuse_ack_and_nack_not_held_test`, `pocket_test.refuse_ack_and_nack_mark_conflict_test` | |
| `PocketWork.EndHoldResult` | `pocket_test.end_held_set_settles_each_record_test`, `pocket_test.end_hold_keeps_place_test`, `pocket_test.end_hold_moves_pocket_test`, `pocket_test.end_hold_idles_empty_pocket_test`, `pocket_test.end_hold_parks_pocket_test` | |
| `PocketWork.Deterministic` | `pocket_property_test.any_calls_follow_the_specifications_test` | The functions are pure: they take and return values (O12) |
| `PocketWork.HeldViewStability` | `pocket_test.held_view_stability_test`, `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.PerPocketNamesAndRanks` | `pocket_test.per_pocket_names_and_ranks_payload_test`, `pocket_test.exact_key_or_none_test`, `board_test.a_remembered_rank_judges_a_publish_test`, `Routes.test_ranks_of_two_pockets_are_not_compared` | |
| `PocketWork.ContiguousPrefixAllocation` | `pocket_test.create_pocket_record_arrival_test`, `pocket_test.publish_revives_pocket_record_arrival_test`, `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.MonotonicKeyRanks` | `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `PocketWork.NoSilentDropOnNormalReturn` | `pocket_property_test.any_calls_follow_the_specifications_test` | |
| `BoardPromises.NumbersRise` | `board_test.numbers_rise_up_to_the_limit_test`, `board_property_test.any_commands_follow_the_specification_test` | |
