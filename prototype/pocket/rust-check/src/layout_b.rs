//! Question 9, layout (b): the outer queue asks one store before it calls the record queue.
//!
//! It works with the crate as it is, at two costs. The outer queue repeats the record queue's rule for
//! a key that left, and works out which keys left, because `end` returns only shed versions. And the
//! ranks are kept twice, because no `RankMemoryKind` remembers nothing.

use crate::store::Store;
use crate::{Owner, name};
use record_queue::RecordQueue;
use std::cmp::Ordering;

#[derive(Default)]
struct OuterQueue {
    queues: [RecordQueue<()>; 2],
    store: Store,
    /// How often this queue judged a key itself. The record queue would give the same answers.
    judged: usize,
}

impl Owner for OuterQueue {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String {
        let queue = &mut self.queues[pocket];
        if !queue.contains_key(key)
            && let Some(last) = self.store.last_rank(pocket, key)
        {
            self.judged += 1;
            match rank.cmp(&last) {
                Ordering::Less => return "Stale".to_owned(),
                Ordering::Equal => return "EqualRank".to_owned(),
                Ordering::Greater => {}
            }
        }
        name(
            queue
                .publish(key.to_owned(), rank, 0, ())
                .map(|result| result.outcome),
        )
    }

    fn consume_all(&mut self, pocket: usize) {
        let queue = &mut self.queues[pocket];
        let held_set = hold_and_ack!(queue);
        let held = queue.held_records();
        queue.end(&held_set).unwrap();
        for version in held {
            if !queue.contains_key(&version.key) {
                self.store.remember(pocket, &version.key, version.rank);
            }
        }
    }
}

#[test]
fn layout_b_works_with_the_crate_as_it_is_and_keeps_each_rank_twice() {
    crate::has_todays_bounds::<OuterQueue>();
    let mut owner = OuterQueue::default();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut owner);
    assert_eq!(owner.judged, 4); // every publish of a key that had left
    for pocket in [0, 1] {
        assert_eq!(owner.store.count(pocket), 1);
        assert_eq!(owner.queues[pocket].remembered_key_count(), 1);
    }
}
