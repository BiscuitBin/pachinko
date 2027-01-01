//! What a queue remembers of a key that has left it.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::panic::{RefUnwindSafe, UnwindSafe};

use record_queue::{Mark, RecordQueue};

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
fn a_queue_can_cross_threads_and_unwinds_as_its_payload_can() {
    const fn check<T: Send + Sync + UnwindSafe + RefUnwindSafe>() {}
    check::<RecordQueue<()>>();
}
