//! Publish: `PublishIntoNewPocket`, `PublishNewKey`, `Supersede`,
//! `DeferBehindHeldVersion`, `DropStalePublish`, the rejected equal rank, and the
//! `PocketTouched` dispatch on a queued or leased pocket; and the publish table
//! against a held record, whatever its mark.

use libpachinko::records::{Position, RecordStatus};
use libpachinko::testing::{PocketStatus, ShedReason};
use libpachinko::{
    Mark, Payload, PocketKey, PublishError, PublishOutcome, Rank, RecordKey, Timestamp, Version,
};

use crate::fixture::{
    Fixture, SUPERSEDED_TTL, ShedRow, T0, config, held_as, invariants, keys, letter_rows, shed_rows,
};

/// `T0` plus `millis`.
const fn at(millis: u64) -> Timestamp {
    T0.saturating_add_millis(millis)
}

fn rank_and_payload(fixture: &Fixture, pocket: &str, key: &str) -> (i64, Vec<u8>) {
    let record = fixture.record(pocket, key);
    (
        record.version.rank.get(),
        record.version.payload.into_bytes(),
    )
}

// scenario: S011
// obligation: rule-success.PublishIntoNewPocket
// obligation: rule-entity-creation.PublishIntoNewPocket.1
// obligation: rule-entity-creation.PublishIntoNewPocket.2
// obligation: entity-fields.Queue
// obligation: entity-fields.Pocket
// obligation: entity-fields.Record
// obligation: entity-relationship.Pocket.records
// obligation: surface-provides.Publishing
#[test]
fn a_publish_into_a_new_pocket_creates_a_queued_pocket_and_record() {
    let mut fixture = Fixture::new();
    assert_eq!(fixture.snapshot().latest, Timestamp::default());
    assert_eq!(fixture.snapshot().next_position, Position::new(0));
    assert_eq!(
        fixture.publish("pk", "a", 3, "x"),
        Ok(PublishOutcome::Created)
    );
    let pocket = fixture.pocket("pk");
    assert_eq!(pocket.status, PocketStatus::Queued);
    assert_eq!(pocket.position, Some(Position::new(0)));
    assert_eq!(pocket.consecutive_expiries, 0);
    let record = fixture.record("pk", "a");
    assert_eq!(record.position, Position::new(1));
    assert_eq!(record.status, RecordStatus::Queued);
    assert_eq!(rank_and_payload(&fixture, "pk", "a"), (3, b"x".to_vec()));
    assert_eq!(fixture.snapshot().next_position, Position::new(2));
    assert_eq!(fixture.snapshot().latest, Timestamp::default());
    assert_eq!(fixture.order(), ["pk"]);
}

// scenario: S012
// obligation: rule-success.PublishNewKey
// obligation: rule-entity-creation.PublishNewKey.1
// obligation: rule-failure.PublishIntoNewPocket.3
// obligation: projection.Pocket.queued_records
#[test]
fn a_publish_of_a_new_key_appends_to_an_existing_pocket() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "x").unwrap();
    assert_eq!(
        fixture.publish("pk", "b", 7, "y"),
        Ok(PublishOutcome::NewKey)
    );
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.pockets.len(), 1);
    assert_eq!(fixture.pocket("pk").position, Some(Position::new(0)));
    let record = fixture.record("pk", "b");
    assert_eq!(
        (record.position, record.status),
        (Position::new(2), RecordStatus::Queued)
    );
    assert_eq!(snapshot.next_position, Position::new(3));
    assert_eq!(keys(&fixture.pull("c1", 10).records), ["a", "b"]);
}

// scenario: S013
// obligation: rule-failure.PublishNewKey.3
#[test]
fn the_same_record_key_in_two_pockets_is_two_records() {
    let mut fixture = Fixture::new();
    assert_eq!(
        fixture.publish("one", "k", 1, "x"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish("two", "k", 1, "y"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(rank_and_payload(&fixture, "one", "k"), (1, b"x".to_vec()));
    assert_eq!(rank_and_payload(&fixture, "two", "k"), (1, b"y".to_vec()));
    assert_ne!(
        fixture.record("one", "k").position,
        fixture.record("two", "k").position
    );
    assert_eq!(fixture.snapshot().superseded.len(), 0);
}

// scenario: S014
// obligation: rule-success.Supersede
// obligation: rule-entity-creation.Supersede.1
// obligation: rule-failure.PublishNewKey.4
// obligation: rule-failure.DeferBehindHeldVersion.6
// obligation: entity-fields.SupersededRecord
// obligation: invariant.SupersededRecord.ShedBeforeExpiry
// obligation: guarantee.EveryDropIsVisible
#[test]
fn a_supersede_replaces_rank_and_payload_in_place_and_sheds_the_loser() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "old").unwrap();
    fixture.publish("pk", "b", 1, "b").unwrap();
    fixture.advance(7);
    assert_eq!(
        fixture.publish("pk", "a", 2, "new"),
        Ok(PublishOutcome::Superseded)
    );
    let record = fixture.record("pk", "a");
    assert_eq!(
        (record.position, record.status),
        (Position::new(1), RecordStatus::Queued)
    );
    assert_eq!(rank_and_payload(&fixture, "pk", "a"), (2, b"new".to_vec()));
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.next_position, Position::new(3));
    let [shed] = snapshot.superseded.as_slice() else {
        panic!("one shed entry")
    };
    assert_eq!(shed.pocket_key.as_str(), "pk");
    assert_eq!(shed.key, RecordKey::new("a"));
    assert_eq!(
        (shed.version.rank, shed.version.payload.clone()),
        (Rank::new(1), Payload::from(b"old".as_slice()))
    );
    assert_eq!(shed.reason, ShedReason::Superseded);
    let now = T0.saturating_add_millis(7);
    assert_eq!((shed.shed_at, shed.expires_at), (now, now + SUPERSEDED_TTL));
    invariants::shed_before_expiry(&snapshot);
}

// scenario: S015
// obligation: guarantee.OldestSlotNewestPayload
// obligation: guarantee.EveryDropIsVisible
#[test]
fn repeated_supersede_keeps_the_first_slot_and_sheds_every_loser() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "v1").unwrap();
    fixture.publish("pk", "b", 1, "b").unwrap();
    for (rank, payload) in [(2, "v2"), (3, "v3"), (4, "v4")] {
        assert_eq!(
            fixture.publish("pk", "a", rank, payload),
            Ok(PublishOutcome::Superseded)
        );
    }
    assert_eq!(fixture.record("pk", "a").position, Position::new(1));
    assert_eq!(rank_and_payload(&fixture, "pk", "a"), (4, b"v4".to_vec()));
    let shed: Vec<(i64, Vec<u8>)> = fixture
        .snapshot()
        .superseded
        .into_iter()
        .map(|s| (s.version.rank.get(), s.version.payload.into_bytes()))
        .collect();
    assert_eq!(
        shed,
        [
            (1, b"v1".to_vec()),
            (2, b"v2".to_vec()),
            (3, b"v3".to_vec())
        ]
    );
    let batch = fixture.pull("c1", 10);
    assert_eq!(keys(&batch.records), ["a", "b"]);
    assert_eq!(batch.records[0].version.rank, Rank::new(4));
}

// scenario: S016
// obligation: rule-success.DropStalePublish
// obligation: rule-entity-creation.DropStalePublish.1
// obligation: rule-failure.Supersede.5
// obligation: guarantee.EveryDropIsVisible
#[test]
fn a_stale_publish_is_shed_not_applied_and_not_an_error() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 5, "kept").unwrap();
    fixture.advance(3);
    assert_eq!(
        fixture.publish("pk", "a", 4, "late"),
        Ok(PublishOutcome::Stale)
    );
    assert_eq!(rank_and_payload(&fixture, "pk", "a"), (5, b"kept".to_vec()));
    let snapshot = fixture.snapshot();
    assert_eq!(snapshot.next_position, Position::new(2));
    let [shed] = snapshot.superseded.as_slice() else {
        panic!("one shed entry")
    };
    assert_eq!(
        (shed.version.rank, shed.reason),
        (Rank::new(4), ShedReason::Stale)
    );
    assert_eq!(shed.version.payload, Payload::from(b"late".as_slice()));
    let now = T0.saturating_add_millis(3);
    assert_eq!((shed.shed_at, shed.expires_at), (now, now + SUPERSEDED_TTL));
}

// scenario: S017
// obligation: rule-failure.DropStalePublish.5
// obligation: guarantee.PublishRefusals
// No rule covers an equal rank, so the publish is refused with `EqualRank` and
// changes nothing, whatever its payload: decided on 2026-11-16, closing open
// question 1.
#[test]
fn an_equal_rank_publish_is_rejected() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 2, "first").unwrap();
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "a", 2, "second"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("a"),
            rank: Rank::new(2)
        })
    );
    assert_eq!(fixture.snapshot(), before);
}

// scenario: S018
// obligation: rule-failure.DropStalePublish.5
#[test]
fn negative_and_zero_ranks_order_like_integers() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", -5, "m5").unwrap();
    assert_eq!(
        fixture.publish("pk", "a", -1, "m1"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", 0, "z"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", -2, "m2"),
        Ok(PublishOutcome::Stale)
    );
    assert_eq!(rank_and_payload(&fixture, "pk", "a"), (0, b"z".to_vec()));
}

// scenario: S019
#[test]
fn large_ranks_keep_full_precision_across_supersede_and_stale() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", i64::MIN, "min").unwrap();
    assert_eq!(
        fixture.publish("pk", "a", i64::MIN + 1, "min+1"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", i64::MAX - 1, "max-1"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", i64::MAX, "max"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", i64::MAX - 1, "late"),
        Ok(PublishOutcome::Stale)
    );
    assert_eq!(
        rank_and_payload(&fixture, "pk", "a"),
        (i64::MAX, b"max".to_vec())
    );
    let shed: Vec<i64> = fixture
        .snapshot()
        .superseded
        .iter()
        .map(|s| s.version.rank.get())
        .collect();
    assert_eq!(shed, [i64::MIN, i64::MIN + 1, i64::MAX - 1, i64::MAX - 1]);
    assert_eq!(
        fixture.pull("c1", 1).records[0].version.rank,
        Rank::new(i64::MAX)
    );
}

// scenario: S020
#[test]
fn payload_bytes_and_keys_round_trip_unchanged() {
    let mut fixture = Fixture::new();
    let every_byte: Vec<u8> = (0..=u8::MAX).collect();
    let (pocket, key) = (
        "my-bucket/2026/\u{fc}n\u{ef}code \u{1f600}",
        "key \u{3b1}\u{3b2} 1",
    );
    let publication = libpachinko::Publication::new(
        PocketKey::new(pocket),
        RecordKey::new(key),
        Version::new(Rank::new(1), Payload::new(every_byte.clone()), None),
    );
    fixture.queue.publish(publication).unwrap();
    let batch = fixture.pull("c1", 1);
    assert_eq!(batch.pocket_key.as_str(), pocket);
    assert_eq!(batch.records[0].key.as_str(), key);
    assert_eq!(
        batch.records[0].version.payload.clone().into_bytes(),
        every_byte
    );
    // No normalisation: case, whitespace, backslash and Unicode forms stay distinct.
    assert_eq!(
        fixture.publish("A/b", "k", 1, "u"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish("a/b", "k", 1, "l"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish(" a /b", "k", 1, "s"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish("a\\b", "k", 1, "bs"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish("a/caf\u{e9}", "k", 1, "nfc"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(
        fixture.publish("a/cafe\u{301}", "k", 1, "nfd"),
        Ok(PublishOutcome::Created)
    );
}

// scenario: S021
#[test]
fn publishing_into_a_leased_pocket_neither_requeues_it_nor_escapes_the_lease() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "a", 1, "a").unwrap();
    let batch = fixture.pull("c1", 10);
    let pocket_before = fixture.pocket("pk");
    let lease_before = fixture.snapshot().leases;
    assert_eq!(
        fixture.publish("pk", "b", 1, "b"),
        Ok(PublishOutcome::NewKey)
    );
    assert_eq!(
        fixture.publish("pk", "a", 2, "a2"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.publish("pk", "a", 0, "a0"),
        Ok(PublishOutcome::Stale)
    );
    let stale = (
        "pk",
        "a",
        0,
        "a0",
        ShedReason::Stale,
        T0,
        T0 + SUPERSEDED_TTL,
    );
    assert_eq!(
        shed_rows(&fixture.snapshot()),
        [stale],
        "the held a1 is not shed; a2 waits behind it"
    );
    let pocket = fixture.pocket("pk");
    assert_eq!(pocket.status, PocketStatus::Leased);
    assert_eq!(pocket.position, pocket_before.position);
    assert_eq!(fixture.order().len(), 0);
    assert_eq!(fixture.snapshot().leases, lease_before);
    assert!(matches!(
        fixture.try_pull("c2", 10),
        Ok(libpachinko::PullOutcome::NoPocketAvailable)
    ));
    let again = fixture.pull("c1", 10);
    assert_eq!(again.lease, batch.lease);
    assert_eq!(keys(&again.records), ["b"]);
}

// scenario: S022
#[test]
fn publishing_into_a_queued_pocket_does_not_move_it_in_the_pocket_order() {
    let mut fixture = Fixture::new();
    fixture.publish("first", "a", 1, "a").unwrap();
    fixture.publish("second", "a", 1, "a").unwrap();
    fixture.publish("first", "b", 1, "b").unwrap();
    fixture.publish("first", "a", 2, "a2").unwrap();
    fixture.publish("first", "a", 0, "a0").unwrap();
    assert_eq!(fixture.pocket("first").position, Some(Position::new(0)));
    assert_eq!(fixture.pocket("first").status, PocketStatus::Queued);
    assert_eq!(fixture.order(), ["first", "second"]);
    invariants::order_is_the_queued_pockets(&fixture.snapshot());
    assert_eq!(fixture.pull("c1", 1).pocket_key.as_str(), "first");
}

/// A publish storm over three pockets and three keys, every publish rule taken.
fn publish_storm() -> Fixture {
    let mut fixture = Fixture::new();
    // Ranks 0 (new), -1 (stale), 2 (supersede), 1 (stale), round by round.
    for rank in [0, -1, 2, 1] {
        for (pocket, key) in ["x", "y", "z"]
            .into_iter()
            .flat_map(|pocket| ["k1", "k2", "k3"].map(|key| (pocket, key)))
        {
            fixture.publish(pocket, key, rank, "v").unwrap();
        }
        fixture.advance(1);
    }
    fixture
}

// obligation: invariant.OnePocketPerKey
// obligation: rule-failure.Supersede.3
// obligation: rule-failure.DeferBehindHeldVersion.3
// obligation: rule-failure.DropStalePublish.3
#[test]
fn one_pocket_per_key_holds_after_publishes_into_new_and_existing_pockets() {
    let snapshot = publish_storm().snapshot();
    assert_eq!(snapshot.pockets.len(), 3);
    invariants::one_pocket_per_key(&snapshot);
}

// obligation: invariant.OneRecordPerKeyPerPocket
// obligation: rule-failure.Supersede.4
// obligation: rule-failure.DeferBehindHeldVersion.4
// obligation: rule-failure.DropStalePublish.4
#[test]
fn one_record_per_key_per_pocket_holds_after_new_keys_supersedes_and_stale_publishes() {
    let snapshot = publish_storm().snapshot();
    assert!(snapshot.pockets.iter().all(|p| p.records.len() == 3));
    invariants::one_record_per_key_per_pocket(&snapshot);
}

// obligation: invariant.UniquePocketPosition
// obligation: invariant.PocketPositionsBelowNext
#[test]
fn pocket_positions_are_unique_and_below_next_after_publishes() {
    let snapshot = publish_storm().snapshot();
    invariants::unique_pocket_position(&snapshot);
    invariants::pocket_positions_below_next(&snapshot);
    invariants::order_is_the_queued_pockets(&snapshot);
}

// obligation: invariant.UniqueRecordPosition
// obligation: invariant.RecordPositionsBelowNext
#[test]
fn record_positions_are_unique_and_below_next_after_publishes() {
    let snapshot = publish_storm().snapshot();
    invariants::unique_record_position(&snapshot);
    invariants::record_positions_below_next(&snapshot);
    assert_eq!(snapshot.next_position, Position::new(12));
}

// obligation: invariant.SupersededRecord.ShedBeforeExpiry
#[test]
fn every_shed_entry_is_shed_before_it_expires() {
    let snapshot = publish_storm().snapshot();
    assert_ne!(snapshot.superseded.len(), 0);
    invariants::shed_before_expiry(&snapshot);
}

/// `pk` with `k` at rank 1, payload `v1`, held by `c1` from `T0` and marked at
/// 10 ms as `mark` says. `k` stands at 1, so the next position is 2. Returns the
/// time of the nack, if `mark` is a nack.
fn held_and_marked(mark: Mark) -> (Fixture, Option<Timestamp>) {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "k", 1, "v1").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.at(10);
    fixture.mark_as("c1", lease, ("pk", "k"), mark);
    let nacked_at = (mark == Mark::Nacked).then_some(at(10));
    (fixture, nacked_at)
}

/// A shed entry of `k` in `pk`, made at 30 ms.
fn shed_at_30(rank: i64, payload: &'static str, reason: ShedReason) -> ShedRow<'static> {
    (
        "pk",
        "k",
        rank,
        payload,
        reason,
        at(30),
        at(30) + SUPERSEDED_TTL,
    )
}

/// Decision 5's publish table against `k`, held and marked as `mark` says: a
/// higher rank is deferred, and a second sheds the deferred version at once.
fn the_publish_table_against_a_held_record(mark: Mark) {
    let (mut fixture, nacked_at) = held_and_marked(mark);
    let deferred = held_as(1, "v1", mark, nacked_at, Some(2));
    fixture.at(20);
    assert_eq!(
        fixture.publish("pk", "k", 3, "v3"),
        Ok(PublishOutcome::Superseded),
        "{mark:?}: higher"
    );
    let record = fixture.record("pk", "k");
    assert_eq!(
        (record.status, record.version.rank),
        (deferred.clone(), Rank::new(3)),
        "{mark:?}: deferred behind the held version"
    );
    let snapshot = fixture.snapshot();
    assert_eq!(shed_rows(&snapshot), [], "{mark:?}: nothing is shed");
    assert_eq!(snapshot.next_position, Position::new(3), "{mark:?}");
    fixture.at(30);
    assert_eq!(
        fixture.publish("pk", "k", 5, "v5"),
        Ok(PublishOutcome::Superseded),
        "{mark:?}: a second higher"
    );
    let v3 = shed_at_30(3, "v3", ShedReason::Superseded);
    assert_eq!(shed_rows(&fixture.snapshot()), [v3], "{mark:?}: v3 at once");
    equal_then_lower(&mut fixture, mark, deferred);
}

/// The rest of the table at 30 ms, with `v5` stored behind the held `v1` and `v3`
/// shed: an equal rank is rejected and a lower one is stale.
fn equal_then_lower(fixture: &mut Fixture, mark: Mark, deferred: RecordStatus) {
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "k", 5, "again"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("k"),
            rank: Rank::new(5)
        }),
        "{mark:?}: equal"
    );
    assert_eq!(
        fixture.snapshot(),
        before,
        "{mark:?}: equal changes nothing"
    );
    assert_eq!(
        fixture.publish("pk", "k", 4, "v4"),
        Ok(PublishOutcome::Stale),
        "{mark:?}: lower"
    );
    let snapshot = fixture.snapshot();
    assert_eq!(
        shed_rows(&snapshot),
        [
            shed_at_30(3, "v3", ShedReason::Superseded),
            shed_at_30(4, "v4", ShedReason::Stale)
        ],
        "{mark:?}"
    );
    assert_eq!(
        letter_rows(&snapshot),
        [],
        "{mark:?}: no dead letter while held"
    );
    let record = fixture.record("pk", "k");
    assert_eq!(
        (record.status, record.version.rank, record.position),
        (deferred, Rank::new(5), Position::new(1)),
        "{mark:?}: v5 keeps v3's arrival position"
    );
    invariants::all(&snapshot);
}

// scenario: S082
// obligation: rule-success.DeferBehindHeldVersion
// obligation: rule-failure.DeferBehindHeldVersion.5
// obligation: rule-failure.DeferBehindHeldVersion.7
// obligation: rule-failure.Supersede.6
// obligation: rule-success.Supersede
// obligation: rule-success.DropStalePublish
// obligation: guarantee.OneVisitPerKeyPerLease
// obligation: guarantee.NothingLostWhileHeld
#[test]
fn a_publish_onto_a_held_record_is_judged_alike_whether_it_is_unsettled_acked_or_nacked() {
    for mark in [Mark::Unsettled, Mark::Acked, Mark::Nacked] {
        the_publish_table_against_a_held_record(mark);
    }
}

// scenario: S083
// obligation: rule-failure.Supersede.5
// obligation: rule-failure.DeferBehindHeldVersion.5
// obligation: rule-failure.DropStalePublish.5
// obligation: guarantee.PublishRefusals
#[test]
fn publishing_again_at_the_held_rank_is_rejected_until_a_newer_version_is_deferred_then_stale() {
    let (mut fixture, _) = held_and_marked(Mark::Unsettled);
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "k", 1, "again"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("k"),
            rank: Rank::new(1)
        }),
        "nothing deferred: the held rank is the stored rank"
    );
    assert_eq!(fixture.snapshot(), before);
    fixture.publish("pk", "k", 3, "v3").unwrap();
    let deferred = held_as(1, "v1", Mark::Unsettled, None, Some(2));
    assert_eq!(fixture.record("pk", "k").status, deferred);
    assert_eq!(
        fixture.publish("pk", "k", 1, "again"),
        Ok(PublishOutcome::Stale),
        "v3 deferred: the held rank is below the stored rank"
    );
    let stale = (
        "pk",
        "k",
        1,
        "again",
        ShedReason::Stale,
        at(10),
        at(10) + SUPERSEDED_TTL,
    );
    assert_eq!(shed_rows(&fixture.snapshot()), [stale]);
    assert_eq!(fixture.record("pk", "k").status, deferred);
}

// scenario: S098
// obligation: rule-failure.Supersede.5
// obligation: rule-failure.DropStalePublish.5
// obligation: guarantee.PublishRefusals
#[test]
fn an_equal_rank_publish_leaves_the_latest_time_alone() {
    let mut fixture = Fixture::new();
    fixture.publish("pk", "q", 2, "q1").unwrap();
    fixture.at(10);
    // Advance `latest` to at(10) via a stale publish on another key.
    fixture.publish("pk", "mark", 2, "m").unwrap();
    fixture.publish("pk", "mark", 1, "stale").unwrap();
    assert_eq!(fixture.snapshot().latest, at(10));

    // Equal rank against a queued record leaves `latest` at 10 when clock is 500.
    fixture.at(500);
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "q", 2, "q2"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("q"),
            rank: Rank::new(2),
        })
    );
    assert_eq!(fixture.snapshot().latest, at(10));
    assert_eq!(fixture.snapshot(), before);

    // Equal rank against a held record (with other bytes) leaves `latest` at 20.
    fixture.at(20);
    let lease = fixture.pull("c1", 10).lease;
    assert_eq!(fixture.snapshot().latest, at(20));
    fixture.at(500);
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "q", 2, "other-bytes"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("q"),
            rank: Rank::new(2),
        })
    );
    assert_eq!(fixture.snapshot().latest, at(20));
    assert_eq!(fixture.snapshot(), before);

    // Equal rank against a deferred rank leaves `latest` alone as well.
    fixture.at(30);
    fixture.publish("pk", "q", 5, "v5").unwrap();
    assert_eq!(fixture.snapshot().latest, at(20));
    fixture.at(500);
    let before = fixture.snapshot();
    assert_eq!(
        fixture.publish("pk", "q", 5, "v5-other"),
        Err(PublishError::EqualRank {
            pocket_key: PocketKey::new("pk"),
            key: RecordKey::new("q"),
            rank: Rank::new(5),
        })
    );
    assert_eq!(fixture.snapshot().latest, at(20));
    assert_eq!(fixture.snapshot(), before);
    fixture.at(600);
    fixture.release("c1", lease).unwrap();
}

// scenario: S099
// obligation: rule-success.PublishIntoNewPocket
// obligation: rule-success.PublishNewKey
// obligation: rule-success.DeferBehindHeldVersion
// obligation: rule-success.Supersede
// obligation: rule-success.DropStalePublish
#[test]
fn only_supersede_and_drop_stale_publish_advance_the_latest_time() {
    let mut fixture = Fixture::new();
    assert_eq!(fixture.snapshot().latest, Timestamp::default());

    assert_eq!(
        fixture.publish("pk", "a", 2, "a1"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(fixture.snapshot().latest, Timestamp::default());

    fixture.at(10);
    assert_eq!(
        fixture.publish("pk", "b", 2, "b1"),
        Ok(PublishOutcome::NewKey)
    );
    assert_eq!(fixture.snapshot().latest, Timestamp::default());

    fixture.at(20);
    assert_eq!(
        fixture.publish("pk", "a", 1, "a-stale"),
        Ok(PublishOutcome::Stale)
    );
    assert_eq!(fixture.snapshot().latest, at(20));

    fixture.at(30);
    fixture.pull("c1", 10);
    assert_eq!(fixture.snapshot().latest, at(30));

    fixture.at(40);
    assert_eq!(
        fixture.publish("pk", "a", 4, "a4"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.snapshot().latest,
        at(30),
        "DeferBehindHeldVersion reads no clock"
    );

    fixture.at(50);
    assert_eq!(
        fixture.publish("pk", "a", 6, "a6"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(
        fixture.snapshot().latest,
        at(50),
        "Supersede over a deferred version advances latest"
    );
    assert_latest_shed(
        &fixture,
        ("pk", "a", 4, "a4", ShedReason::Superseded, at(50)),
    );

    check_backward_clock_publishes(&mut fixture);
    invariants::all(&fixture.snapshot());
}

fn assert_latest_shed(
    fixture: &Fixture,
    (pocket, key, rank, payload, reason, stamped): (&str, &str, i64, &str, ShedReason, Timestamp),
) {
    assert_eq!(
        shed_rows(&fixture.snapshot()).last().copied(),
        Some((
            pocket,
            key,
            rank,
            payload,
            reason,
            stamped,
            stamped + SUPERSEDED_TTL
        ))
    );
}

fn check_backward_clock_publishes(fixture: &mut Fixture) {
    fixture.at(60);
    assert_eq!(
        fixture.publish("other", "x", 2, "x1"),
        Ok(PublishOutcome::Created)
    );
    assert_eq!(fixture.snapshot().latest, at(50));

    fixture.at(25);
    assert_eq!(
        fixture.publish("other", "x", 3, "x3"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(fixture.snapshot().latest, at(50));
    assert_latest_shed(
        fixture,
        ("other", "x", 2, "x1", ShedReason::Superseded, at(50)),
    );

    assert_eq!(
        fixture.publish("other", "x", 1, "x-stale"),
        Ok(PublishOutcome::Stale)
    );
    assert_eq!(fixture.snapshot().latest, at(50));
    assert_latest_shed(
        fixture,
        ("other", "x", 1, "x-stale", ShedReason::Stale, at(50)),
    );

    fixture.at(70);
    assert_eq!(
        fixture.publish("other", "x", 4, "x4"),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(fixture.snapshot().latest, at(70));
    assert_latest_shed(
        fixture,
        ("other", "x", 3, "x3", ShedReason::Superseded, at(70)),
    );
}

// obligation: enum-comparable.PublishOutcome
#[test]
fn every_publish_outcome_is_distinct() {
    assert_ne!(PublishOutcome::Created, PublishOutcome::NewKey);
    assert_ne!(PublishOutcome::Created, PublishOutcome::Superseded);
    assert_ne!(PublishOutcome::Created, PublishOutcome::Stale);
    assert_ne!(PublishOutcome::NewKey, PublishOutcome::Superseded);
    assert_ne!(PublishOutcome::NewKey, PublishOutcome::Stale);
    assert_ne!(PublishOutcome::Superseded, PublishOutcome::Stale);
}

// scenario: S108
// obligation: rule-success.PublishNewKey
// obligation: rule-success.ReviveParkedPocket
#[test]
fn a_publish_into_a_parked_pocket_with_no_records_revives_it() {
    let mut cfg = config();
    cfg.lease_ttl = std::time::Duration::from_millis(10);
    cfg.max_consecutive_expiries = 1;
    let mut fixture = Fixture::with_config(cfg);
    fixture.publish("p", "k1", 1, "v1").unwrap();
    fixture.publish("other", "o1", 1, "o1").unwrap();
    let lease = fixture.pull("c1", 10).lease;
    fixture.ack("c1", lease, "p", "k1").unwrap();
    fixture.advance(10);
    fixture.tick();
    let parked = fixture.pocket("p");
    assert_eq!(
        (
            parked.status,
            parked.position,
            parked.consecutive_expiries,
            parked.records.len()
        ),
        (PocketStatus::Parked, None, 1, 0)
    );
    let next = fixture.snapshot().next_position;
    assert_eq!(
        fixture.publish("p", "k1", 1, "v1"),
        Ok(PublishOutcome::NewKey),
        "a publish into a parked pocket with no records answers NewKey and revives it"
    );
    let revived = fixture.pocket("p");
    assert_eq!(
        (
            revived.status,
            revived.position,
            revived.consecutive_expiries
        ),
        (PocketStatus::Queued, Some(next.next()), 0)
    );
    assert_eq!(fixture.order(), ["other", "p"]);
    invariants::all(&fixture.snapshot());
}

/// A clock that counts every read, for S116's zero-read check on refused publishes.
#[derive(Clone, Debug)]
struct CountingClock {
    now: std::sync::Arc<std::sync::atomic::AtomicU64>,
    reads: std::sync::Arc<std::sync::atomic::AtomicUsize>,
}

impl CountingClock {
    fn new(at: Timestamp) -> Self {
        Self {
            now: std::sync::Arc::new(std::sync::atomic::AtomicU64::new(at.as_millis())),
            reads: std::sync::Arc::new(std::sync::atomic::AtomicUsize::new(0)),
        }
    }

    fn set(&self, at: Timestamp) {
        self.now
            .store(at.as_millis(), std::sync::atomic::Ordering::SeqCst);
    }

    fn reads(&self) -> usize {
        self.reads.load(std::sync::atomic::Ordering::SeqCst)
    }
}

impl libpachinko::clock::Clock for CountingClock {
    fn now(&self) -> Timestamp {
        self.reads.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
        Timestamp::from_millis(self.now.load(std::sync::atomic::Ordering::SeqCst))
    }
}

const INVALID_RECORD_NAMES: &[(&str, &str)] = &[
    ("", "k"),
    ("a", ""),
    ("/a", "k"),
    ("a/", "k"),
    ("a//b", "k"),
    ("a", "b/c"),
    (".", "k"),
    ("..", "k"),
    ("a/./b", "k"),
    ("a/../b", "k"),
    ("a", "."),
    ("a", ".."),
    ("a\0b", "k"),
    ("a\rb", "k"),
    ("a\nb", "k"),
    ("a", "k\0"),
    ("a", "k\r"),
    ("a", "k\n"),
];

// scenario: S116
// obligation: guarantee.PublishRefusals
// obligation: rule-failure.PublishIntoNewPocket.2
// obligation: rule-failure.PublishNewKey.2
// obligation: rule-failure.Supersede.2
// obligation: rule-failure.DeferBehindHeldVersion.2
// obligation: rule-failure.DropStalePublish.2
#[test]
fn invalid_record_names_are_refused_without_changing_state_or_reading_the_clock() {
    let clock = CountingClock::new(T0);
    let mut queue = libpachinko::Queue::<libpachinko::records::MemoryRecords, _, _>::new(
        config(),
        clock.clone(),
        libpachinko::lease_ids::CountingLeaseIds::default(),
    )
    .unwrap();
    let make = |pocket: &str, key: &str, rank: i64| {
        libpachinko::Publication::new(
            PocketKey::new(pocket),
            RecordKey::new(key),
            Version::new(Rank::new(rank), Payload::from(b"v".as_slice()), None),
        )
    };
    let max_pocket = "p".repeat(1_022);
    for (pocket, key) in [
        (max_pocket.as_str(), "k"),
        (".hidden/sub", "receipt.v1.pdf"),
        ("a", "x%2Fy"),
    ] {
        assert_eq!(
            queue.publish(make(pocket, key, 1)),
            Ok(PublishOutcome::Created)
        );
    }
    let too_long_pocket = "p".repeat(1_023);
    let multi_byte_over = format!("a/{}", "\u{1f600}".repeat(256)); // 1 + 1 + 1024 = 1026
    let long_cases = [
        (too_long_pocket.as_str(), "k"),
        (multi_byte_over.as_str(), "k"),
    ];
    clock.set(at(500));
    let before = queue.snapshot();
    let reads_before = clock.reads();
    for &(pocket, key) in INVALID_RECORD_NAMES.iter().chain(&long_cases) {
        let expected = PublishError::InvalidRecordName {
            pocket_key: PocketKey::new(pocket),
            record_key: RecordKey::new(key),
        };
        assert_eq!(queue.publish(make(pocket, key, 1)), Err(expected));
        assert_eq!(queue.snapshot(), before, "({pocket:?}, {key:?})");
        assert_eq!(clock.reads(), reads_before, "({pocket:?}, {key:?})");
    }
    invariants::all(&queue.snapshot());
}

fn publish_traced(
    fixture: &mut Fixture,
    rank: i64,
    payload: &str,
    ctx: Option<libpachinko::TraceContext>,
) -> PublishOutcome {
    fixture
        .publish_version("pk", "k", crate::fixture::version(rank, payload, ctx))
        .unwrap()
}

// scenario: S119
#[test]
fn queued_supersede_replaces_trace_context_and_retains_losers_context() {
    use crate::fixture::trace_ctx;

    let old = trace_ctx(
        "00-11111111111111111111111111111111-1111111111111111-01",
        Some("old=1"),
    );
    let new = trace_ctx(
        "00-22222222222222222222222222222222-2222222222222222-01",
        Some("new=2"),
    );
    let mut fixture = Fixture::new();
    assert_eq!(
        publish_traced(&mut fixture, 1, "v1", Some(old.clone())),
        PublishOutcome::Created
    );
    fixture.advance(5);
    assert_eq!(
        publish_traced(&mut fixture, 2, "v2", Some(new.clone())),
        PublishOutcome::Superseded
    );
    assert_eq!(
        fixture.record("pk", "k").version.trace_context,
        Some(new.clone())
    );
    let snap = fixture.snapshot();
    assert_eq!(snap.superseded.len(), 1);
    assert_eq!(snap.superseded[0].version.trace_context, Some(old));
    assert_eq!(snap.superseded[0].reason, ShedReason::Superseded);
    assert_eq!(
        fixture.pull("c1", 10).records[0].version.trace_context,
        Some(new)
    );
    fixture.check();
}

fn check_untraced_deferred_winners(
    ctx_a: &libpachinko::TraceContext,
    ctx_b: &libpachinko::TraceContext,
) {
    // (b) Deferred replacement with None promotes None.
    let mut fixture = Fixture::new();
    publish_traced(&mut fixture, 1, "v1", Some(ctx_a.clone()));
    let lease = fixture.pull("c1", 10).lease;
    publish_traced(&mut fixture, 2, "v2", Some(ctx_b.clone()));
    publish_traced(&mut fixture, 3, "v3", None);
    assert_eq!(fixture.record("pk", "k").version.trace_context, None);
    assert_eq!(
        fixture.snapshot().superseded[0].version.trace_context,
        Some(ctx_b.clone())
    );
    fixture.ack("c1", lease, "pk", "k").unwrap();
    fixture.release("c1", lease).unwrap();
    assert_eq!(
        fixture.pull("c2", 10).records[0].version.trace_context,
        None
    );

    // (c) First deferral with None behind traced held A keeps A and promotes None.
    let mut fixture = Fixture::new();
    publish_traced(&mut fixture, 1, "v1", Some(ctx_a.clone()));
    let lease = fixture.pull("c1", 10).lease;
    publish_traced(&mut fixture, 2, "v2", None);
    assert_eq!(
        fixture.lease_view("c1").unwrap().records[0]
            .version
            .trace_context,
        Some(ctx_a.clone())
    );
    assert_eq!(fixture.record("pk", "k").version.trace_context, None);
    fixture.ack("c1", lease, "pk", "k").unwrap();
    fixture.release("c1", lease).unwrap();
    assert_eq!(
        fixture.pull("c2", 10).records[0].version.trace_context,
        None
    );
    fixture.check();
}

// scenario: S122
#[test]
fn untraced_winner_clears_trace_context_without_inheriting() {
    use crate::fixture::trace_ctx;

    let ctx_a = trace_ctx(
        "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01",
        Some("a=1"),
    );
    let ctx_b = trace_ctx(
        "00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01",
        Some("b=2"),
    );
    // (a) Queued replacement clears context.
    let mut fixture = Fixture::new();
    publish_traced(&mut fixture, 1, "v1", Some(ctx_a.clone()));
    assert_eq!(
        publish_traced(&mut fixture, 2, "v2", None),
        PublishOutcome::Superseded
    );
    assert_eq!(fixture.record("pk", "k").version.trace_context, None);
    assert_eq!(
        fixture.snapshot().superseded[0].version.trace_context,
        Some(ctx_a.clone())
    );
    assert_eq!(
        fixture.pull("c1", 10).records[0].version.trace_context,
        None
    );
    check_untraced_deferred_winners(&ctx_a, &ctx_b);
}

// scenario: S123
#[test]
fn stale_publish_leaves_stored_trace_context_unchanged_and_sheds_its_own() {
    use crate::fixture::trace_ctx;

    let ctx_a = trace_ctx(
        "00-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa-1111111111111111-01",
        Some("a=1"),
    );
    let ctx_b = trace_ctx(
        "00-bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb-2222222222222222-01",
        Some("b=2"),
    );
    let ctx_s1 = trace_ctx(
        "00-11111111111111111111111111111111-9999999999999991-01",
        Some("s=1"),
    );
    let ctx_s2 = trace_ctx(
        "00-22222222222222222222222222222222-9999999999999992-01",
        Some("s=2"),
    );

    let mut fixture = Fixture::new();
    publish_traced(&mut fixture, 2, "v2", Some(ctx_a.clone()));
    assert_eq!(
        publish_traced(&mut fixture, 1, "stale1", Some(ctx_s1.clone())),
        PublishOutcome::Stale
    );
    assert_eq!(
        fixture.record("pk", "k").version.trace_context,
        Some(ctx_a.clone())
    );
    fixture.pull("c1", 10);
    publish_traced(&mut fixture, 4, "v4", Some(ctx_b.clone()));
    assert_eq!(
        publish_traced(&mut fixture, 2, "stale2", Some(ctx_s2.clone())),
        PublishOutcome::Stale
    );
    assert_eq!(
        fixture.lease_view("c1").unwrap().records[0]
            .version
            .trace_context,
        Some(ctx_a)
    );
    assert_eq!(fixture.record("pk", "k").version.trace_context, Some(ctx_b));
    let shed: Vec<_> = fixture
        .snapshot()
        .superseded
        .into_iter()
        .map(|s| (s.version.rank.get(), s.version.trace_context, s.reason))
        .collect();
    assert_eq!(
        shed,
        [
            (1, Some(ctx_s1), ShedReason::Stale),
            (2, Some(ctx_s2), ShedReason::Stale)
        ]
    );
    fixture.check();
}
