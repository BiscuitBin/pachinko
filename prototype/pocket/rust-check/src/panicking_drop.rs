//! A payload that panics when it is dropped must not cost a remembered rank.
//!
//! `record-queue` remembers each rank before it drops the acked payloads, so the changed copy has to do
//! the same, for a memory that it stores and for one that it is lent.

use crate::name;
use record_queue_open::LentRanks;
use std::collections::BTreeMap;
use std::panic::{AssertUnwindSafe, catch_unwind};

/// Panics on drop if it is the original. A copy does not.
struct Payload {
    original: bool,
}

impl Clone for Payload {
    fn clone(&self) -> Self {
        Self { original: false }
    }
}

impl Drop for Payload {
    fn drop(&mut self) {
        assert!(!self.original, "a payload panics on purpose");
    }
}

const ORIGINAL: Payload = Payload { original: true };
const HARMLESS: Payload = Payload { original: false };

/// Consumes k@5 while its payload panics, then returns the answer to k@4.
macro_rules! answer_after_the_panic {
    ($queue:expr) => {{
        let mut queue = $queue;
        queue.publish("k".to_owned(), 5, 0, ORIGINAL).unwrap();
        let held_set = hold_and_ack!(queue);
        assert!(catch_unwind(AssertUnwindSafe(|| queue.end(&held_set))).is_err());
        name(
            queue
                .publish("k".to_owned(), 4, 0, HARMLESS)
                .map(|result| result.outcome),
        )
    }};
}

#[derive(Default)]
struct Ranks(BTreeMap<String, i64>);

impl LentRanks for Ranks {
    fn last_rank(&self, key: &str) -> Option<i64> {
        self.0.get(key).copied()
    }

    fn remember(&mut self, key: &str, rank: i64) {
        self.0.insert(key.to_owned(), rank);
    }
}

#[test]
fn a_panicking_drop_costs_no_rank_in_any_form() {
    assert_eq!(
        answer_after_the_panic!(record_queue::RecordQueue::<Payload>::new()),
        "Stale"
    );
    assert_eq!(
        answer_after_the_panic!(record_queue_open::RecordQueue::<Payload>::new()),
        "Stale"
    );

    let mut ranks = Ranks::default();
    let mut queue = record_queue_open::RecordQueue::<Payload>::new();
    queue
        .publish_with(&ranks, "k".to_owned(), 5, 0, ORIGINAL)
        .unwrap();
    let held_set = hold_and_ack!(queue);
    assert!(catch_unwind(AssertUnwindSafe(|| queue.end_with(&mut ranks, &held_set))).is_err());
    let answer = queue.publish_with(&ranks, "k".to_owned(), 4, 0, HARMLESS);
    assert_eq!(name(answer.map(|result| result.outcome)), "Stale");
}
