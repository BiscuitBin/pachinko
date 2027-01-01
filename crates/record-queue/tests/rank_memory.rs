//! What a queue remembers of a key that has left it.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::panic::{RefUnwindSafe, UnwindSafe};

use record_queue::{Mark, PublishOutcome, RankMemoryKind, RecordQueue, Refusal, ShedReason};

/// Holds "a", marks it, publishes any newer version, and ends the held set. `None` if a call is
/// refused.
fn hold(queue: &mut RecordQueue<i64>, mark: Mark, newer: Option<i64>) -> Option<()> {
    queue.pull(None).ok()?;
    let held_set = queue.open_held_set()?;
    match mark {
        Mark::Acked => queue.ack(&held_set, "a").ok()?,
        Mark::Nacked => queue.nack(&held_set, "a", None).ok()?,
        _ => {}
    }
    if let Some(rank) = newer {
        queue.publish("a".to_owned(), rank, 0, rank).ok()?;
    }
    queue.end(&held_set).ok().map(drop)
}

#[test]
fn a_key_is_remembered_when_its_record_leaves_and_not_before() {
    for mark in [Mark::Acked, Mark::Nacked] {
        let mut queue = RecordQueue::new();
        queue.publish("a".to_owned(), 1, 0, 1).expect("a new key");
        for (mark, newer) in [
            (Mark::Unsettled, None),
            (Mark::Unsettled, Some(2)),
            (mark, Some(3)),
        ] {
            hold(&mut queue, mark, newer).expect("accepted");
            assert_eq!((queue.len(), queue.remembered_key_count()), (1, 0));
        }
        hold(&mut queue, mark, None).expect("accepted");
        assert_eq!((queue.len(), queue.remembered_key_count()), (0, 1));
    }
}

#[test]
fn every_way_to_create_a_queue_gives_it_a_memory() {
    let explicit = RecordQueue::with_rank_memory(RankMemoryKind::EveryKey);
    for mut queue in [RecordQueue::new(), RecordQueue::default(), explicit] {
        queue.publish("a".to_owned(), 1, 0, 1).expect("a new key");
        hold(&mut queue, Mark::Acked, None).expect("accepted");
        assert_eq!(queue.remembered_key_count(), 1);
    }
}

#[test]
fn rank_memory_kinds_can_be_compared() {
    const fn check<T: Eq>() {}
    check::<RankMemoryKind>();
}

#[test]
fn a_queue_can_cross_threads_and_unwinds_as_its_payload_can() {
    const fn check<T: Send + Sync + UnwindSafe + RefUnwindSafe>() {}
    check::<RecordQueue<()>>();
}

#[test]
fn a_key_that_left_returns_only_at_a_higher_rank() {
    for mark in [Mark::Acked, Mark::Nacked] {
        let mut queue = RecordQueue::new();
        queue.publish("a".to_owned(), 5, 0, 5).expect("a new key");
        hold(&mut queue, mark, None).expect("accepted");
        assert_eq!(
            queue.publish("a".to_owned(), 5, 1, 0),
            Err(Refusal::EqualRank)
        );
        let stale = queue.publish("a".to_owned(), 4, 1, 40).expect("accepted");
        assert_eq!(stale.outcome, PublishOutcome::Stale);
        let shed = stale.shed.expect("the version itself");
        assert_eq!((shed.key.as_str(), shed.rank, shed.payload), ("a", 4, 40));
        assert_eq!((shed.reason, shed.note), (ShedReason::Stale, None));
        assert!(queue.is_empty());
        let returned = queue.publish("a".to_owned(), 6, 1, 6).expect("accepted");
        assert_eq!(
            (returned.outcome, returned.shed),
            (PublishOutcome::NewKey, None)
        );
        assert_eq!((queue.len(), queue.remembered_key_count()), (1, 1));
    }
}

#[test]
fn a_key_that_left_at_the_highest_rank_never_returns() {
    let mut queue = RecordQueue::new();
    queue
        .publish("a".to_owned(), i64::MAX, 0, 0)
        .expect("a new key");
    hold(&mut queue, Mark::Acked, None).expect("accepted");
    let mut publish = |rank| queue.publish("a".to_owned(), rank, 0, rank);
    assert_eq!(publish(i64::MAX), Err(Refusal::EqualRank));
    let stale = publish(i64::MAX - 1).expect("accepted");
    assert_eq!(stale.outcome, PublishOutcome::Stale);
}

#[test]
fn a_key_that_returns_takes_its_new_arrival() {
    let mut queue = RecordQueue::new();
    queue.publish("a".to_owned(), 1, 0, 1).expect("a new key");
    hold(&mut queue, Mark::Acked, None).expect("accepted");
    queue.publish("b".to_owned(), 1, 1, 1).expect("a new key");
    queue
        .publish("a".to_owned(), 2, 2, 2)
        .expect("a higher rank");
    queue.pull(None).expect("no held set is open");
    let held = queue.held_records();
    assert!(held.iter().map(|view| view.key.as_str()).eq(["b", "a"]));
}

#[test]
fn a_clone_copies_the_remembered_ranks_and_no_two_queues_share_them() {
    let equal = Err(Refusal::EqualRank);
    let mut original = RecordQueue::new();
    original
        .publish("a".to_owned(), 1, 0, 1)
        .expect("a new key");
    let before = original.clone();
    let mut separate: RecordQueue<i64> = RecordQueue::new();
    hold(&mut original, Mark::Acked, None).expect("accepted");
    assert_eq!(before.remembered_key_count(), 0);
    separate
        .publish("a".to_owned(), 1, 0, 1)
        .expect("a new key");
    let mut after = original.clone();
    assert_eq!(after.publish("a".to_owned(), 1, 0, 1), equal);
    after
        .publish("a".to_owned(), 2, 0, 2)
        .expect("a higher rank");
    hold(&mut after, Mark::Acked, None).expect("accepted");
    assert_eq!(after.publish("a".to_owned(), 2, 0, 2), equal);
    let higher = original.publish("a".to_owned(), 2, 0, 2);
    assert!(higher.is_ok_and(|result| result.outcome == PublishOutcome::NewKey));
}
