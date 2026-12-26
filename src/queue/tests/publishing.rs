//! The `Publishing` surface, and what a lease's end makes of the versions published.

use std::thread;

use super::checked::{CONFIG, Checked};
use crate::queue::{Config, PocketFate, PublishOutcome, PullOutcome, Queue, RecordName, Refusal};

#[tokio::test(start_paused = true)]
async fn publish_into_new_pocket_queues_the_pocket_and_its_record() {
    let queue = Checked::new(CONFIG);
    assert_eq!(queue.publish("b", "k1", 1), Ok(PublishOutcome::Created));
    assert_eq!(queue.publish("a", "k1", 1), Ok(PublishOutcome::Created));
    assert_eq!(queue.batch("c1", 1).1, "b: k1@1");
    assert_eq!(queue.batch("c2", 1).1, "a: k1@1");
}

#[tokio::test(start_paused = true)]
async fn publish_new_key_goes_behind_the_pockets_records() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k2", 1).unwrap();
    assert_eq!(queue.publish("a", "k1", 1), Ok(PublishOutcome::NewKey));
    assert_eq!(queue.batch("c1", 10).1, "a: k2@1 k1@1");
}

#[tokio::test(start_paused = true)]
async fn supersede_replaces_a_queued_version_in_place_and_sheds_it_at_once() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    queue.publish("a", "k2", 1).unwrap();
    assert_eq!(queue.publish("a", "k1", 2), Ok(PublishOutcome::Superseded));
    assert_eq!(queue.superseded(), ["a/k1@1 superseded"]);
    assert_eq!(queue.batch("c1", 10).1, "a: k1@2 k2@1");
}

#[tokio::test(start_paused = true)]
async fn drop_stale_publish_sheds_the_publish_and_changes_no_record() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 5).unwrap();
    assert_eq!(queue.publish("a", "k1", 4), Ok(PublishOutcome::Stale));
    assert_eq!(queue.superseded(), ["a/k1@4 stale"]);
    assert_eq!(queue.batch("c1", 10).1, "a: k1@5");
}

#[tokio::test(start_paused = true)]
async fn publish_refusals_refuse_an_equal_rank_whatever_state_the_record_is_in() {
    let queue = Checked::new(CONFIG);
    let equal_rank = |rank| {
        Err(Refusal::EqualRank {
            pocket_key: "a".to_owned(),
            record_key: "k1".to_owned(),
            rank,
        })
    };
    queue.publish("a", "k1", 1).unwrap();
    assert_eq!(queue.publish("a", "k1", 1), equal_rank(1));

    let (lease, _) = queue.batch("c1", 1);
    assert_eq!(queue.publish("a", "k1", 1), equal_rank(1));
    queue.ack("c1", lease, "a", "k1").unwrap();
    assert_eq!(queue.publish("a", "k1", 1), equal_rank(1));

    // With a newer version deferred, that one's rank is the stored rank.
    queue.publish("a", "k1", 2).unwrap();
    assert_eq!(queue.publish("a", "k1", 2), equal_rank(2));
    assert_eq!(queue.publish("a", "k1", 1), Ok(PublishOutcome::Stale));
}

#[tokio::test(start_paused = true)]
async fn publish_refusals_refuse_an_invalid_record_name() {
    let queue = Checked::new(CONFIG);
    let refused = Refusal::InvalidRecordName {
        pocket_key: "a".to_owned(),
        record_key: "b/c".to_owned(),
    };
    assert_eq!(queue.publish("a", "b/c", 1), Err(refused));
}

#[tokio::test(start_paused = true)]
async fn ranks_order_over_the_whole_signed_64_bit_range() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", i64::MIN).unwrap();
    assert_eq!(
        queue.publish("a", "k1", i64::MAX),
        Ok(PublishOutcome::Superseded)
    );
    assert_eq!(queue.publish("a", "k1", -1), Ok(PublishOutcome::Stale));
}

#[tokio::test(start_paused = true)]
async fn defer_behind_held_version_leaves_the_held_set_as_it_was() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);

    assert_eq!(queue.publish("a", "k1", 2), Ok(PublishOutcome::Superseded));
    assert_eq!(queue.superseded(), [""; 0]);
    assert_eq!(queue.held("c1"), "k1@1 unsettled");
    // OneVisitPerKeyPerLease: the newer version is not handed out under this lease.
    assert_eq!(queue.batch("c1", 10), (lease, "a:".to_owned()));

    // A deferred version is one nobody holds, so the next one supersedes it at once.
    assert_eq!(queue.publish("a", "k1", 3), Ok(PublishOutcome::Superseded));
    assert_eq!(queue.superseded(), ["a/k1@2 superseded"]);
    assert_eq!(queue.held("c1"), "k1@1 unsettled");
}

#[tokio::test(start_paused = true)]
async fn revive_idle_pocket_queues_it_at_the_back() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.ack("c1", lease, "a", "k1").unwrap();
    assert_eq!(queue.release("c1", lease), Ok(PocketFate::Idle));
    assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);

    queue.publish("b", "k1", 1).unwrap();
    // The consumed key is gone, so any rank is new.
    assert_eq!(queue.publish("a", "k1", 0), Ok(PublishOutcome::NewKey));
    assert_eq!(queue.batch("c1", 1).1, "b: k1@1");
    assert_eq!(queue.batch("c2", 1).1, "a: k1@0");
}

#[tokio::test(start_paused = true)]
async fn revive_idle_pocket_resets_the_count_of_lapses() {
    let queue = Checked::new(Config {
        max_consecutive_expiries: 2,
        ..CONFIG
    });
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.ack("c1", lease, "a", "k1").unwrap();
    queue.lapse().await;

    queue.publish("a", "k2", 1).unwrap();
    queue.batch("c1", 1);
    // Counted with the lapse before the pocket went idle, this one would park it.
    queue.lapse().await;
    assert_eq!(queue.batch("c1", 1).1, "a: k2@1");
}

#[tokio::test(start_paused = true)]
async fn revive_parked_pocket_takes_a_publish_that_adds_or_raises_a_record() {
    for (record_key, rank, revived) in [("k1", 2, true), ("k2", 1, true), ("k1", 0, false)] {
        let queue = Checked::new(CONFIG);
        queue.publish("a", "k1", 1).unwrap();
        for _ in 0..3 {
            queue.batch("c1", 1);
            queue.lapse().await;
        }
        assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);
        assert!(queue.publish("a", "k1", 1).is_err());
        assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);

        queue.publish("a", record_key, rank).unwrap();
        let claimed = matches!(queue.pull("c1", 1), PullOutcome::Batch(_));
        assert_eq!(claimed, revived, "{record_key}@{rank}");
        if revived {
            // The count starts again: one lapse no longer parks the pocket.
            queue.lapse().await;
            queue.batch("c1", 1);
        }
    }
}

/// The table under "Lease end": what `k1@1` and a version deferred behind it become, by mark.
/// `k2`, queued after `k1` and before the deferral, shows where the record then stands.
async fn lease_end(mark: &str, deferred: bool, by_lapse: bool) -> (String, Vec<String>) {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.publish("a", "k2", 1).unwrap();
    if deferred {
        // The arrival position is the first deferred version's, whichever version waits last.
        queue.publish("a", "k1", 2).unwrap();
        queue.publish("a", "k3", 1).unwrap();
        queue.publish("a", "k1", 3).unwrap();
    }
    match mark {
        "acked" => drop(queue.ack("c1", lease, "a", "k1").unwrap()),
        "nacked" => drop(queue.nack("c1", lease, "a", "k1").unwrap()),
        _ => {}
    }
    if by_lapse {
        assert_eq!(queue.lapse().await.lapsed, [lease]);
    } else {
        assert_eq!(queue.release("c1", lease), Ok(PocketFate::Queued));
    }
    let shed = [queue.superseded(), queue.dead_letters()].concat();
    (queue.batch("c2", 10).1, shed)
}

/// `MarksStandHoweverLeaseEnds`: a release and a lapse read the marks alike.
async fn assert_lease_end(mark: &str, deferred: bool, batch: &str, shed: &[&str]) {
    for by_lapse in [false, true] {
        let (batch_after, shed_after) = lease_end(mark, deferred, by_lapse).await;
        assert_eq!(batch_after, batch, "by lapse: {by_lapse}");
        assert_eq!(shed_after, shed, "by lapse: {by_lapse}");
    }
}

#[tokio::test(start_paused = true)]
async fn requeue_unsettled_record() {
    assert_lease_end("unsettled", false, "a: k1@1 k2@1", &[]).await;
}

#[tokio::test(start_paused = true)]
async fn supersede_unsettled_held_version() {
    let shed = ["a/k1@2 superseded", "a/k1@1 superseded"];
    assert_lease_end("unsettled", true, "a: k1@3 k2@1 k3@1", &shed).await;
}

#[tokio::test(start_paused = true)]
async fn consume_acked_record() {
    assert_lease_end("acked", false, "a: k2@1", &[]).await;
}

#[tokio::test(start_paused = true)]
async fn consume_acked_version_queue_deferred() {
    let shed = ["a/k1@2 superseded"];
    assert_lease_end("acked", true, "a: k2@1 k1@3 k3@1", &shed).await;
}

#[tokio::test(start_paused = true)]
async fn dead_letter_nacked_record() {
    assert_lease_end("nacked", false, "a: k2@1", &["a/k1@1 c1"]).await;
}

#[tokio::test(start_paused = true)]
async fn dead_letter_nacked_version_queue_deferred() {
    let shed = ["a/k1@2 superseded", "a/k1@1 c1"];
    assert_lease_end("nacked", true, "a: k2@1 k1@3 k3@1", &shed).await;
}

#[tokio::test(start_paused = true)]
async fn oldest_slot_newest_payload_through_any_number_of_leases() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    queue.publish("a", "k2", 1).unwrap();
    for rank in 2..5 {
        let (lease, _) = queue.batch("c1", 1);
        queue.publish("a", "k1", rank).unwrap();
        queue.release("c1", lease).unwrap();
    }
    assert_eq!(queue.batch("c1", 10).1, "a: k1@4 k2@1");
}

#[tokio::test(start_paused = true)]
async fn never_refused_for_capacity() {
    let queue = Checked::new(CONFIG);
    for rank in 0..500 {
        assert!(queue.publish("a", "k1", rank).is_ok());
    }
    assert_eq!(queue.superseded().len(), 499);
}

#[tokio::test(start_paused = true)]
async fn publish_batch_lets_no_pull_between_two_rows() {
    let queue = Queue::start(Config {
        max_pull_batch: i64::MAX,
        ..CONFIG
    })
    .unwrap();
    let rows = (0..10_000).map(|row| {
        let name = RecordName::new("a".to_owned(), format!("k{row}")).unwrap();
        (name, 1, Vec::new())
    });
    let rows = rows.collect();
    thread::scope(|scope| {
        scope.spawn(|| queue.publish_batch(rows));
        let mut outcome = PullOutcome::NoPocketAvailable;
        while outcome == PullOutcome::NoPocketAvailable {
            outcome = queue.pull("c1", i64::MAX);
        }
        let PullOutcome::Batch(batch) = outcome else {
            panic!("no batch");
        };
        assert_eq!(batch.records.len(), 10_000);
    });
}
