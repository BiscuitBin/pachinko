//! Question 9, layout (c): one store, and each record queue is lent a view of it for each call.
//!
//! It needs a changed `record-queue`: `publish_with` and `end_with` in the copy. A lent view needs no
//! `boxed_clone`. The owner's own clone copies the queues and the store together, and shares nothing.

use crate::store::Store;
use crate::{Owner, name};
use record_queue_open::{LentRanks, RecordQueue};

struct View<'a> {
    store: &'a mut Store,
    pocket: usize,
}

impl LentRanks for View<'_> {
    fn last_rank(&self, key: &str) -> Option<i64> {
        self.store.last_rank(self.pocket, key)
    }

    fn remember(&mut self, key: &str, rank: i64) {
        self.store.remember(self.pocket, key, rank);
    }
}

#[derive(Clone, Default)]
struct OuterQueue {
    queues: [RecordQueue<()>; 2],
    store: Store,
}

impl Owner for OuterQueue {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String {
        let store = &mut self.store;
        let view = View { store, pocket };
        let answer = self.queues[pocket].publish_with(&view, key.to_owned(), rank, 0, ());
        name(answer.map(|result| result.outcome))
    }

    fn consume_all(&mut self, pocket: usize) {
        let queue = &mut self.queues[pocket];
        let held_set = hold_and_ack!(queue);
        let store = &mut self.store;
        queue
            .end_with(&mut View { store, pocket }, &held_set)
            .unwrap();
    }
}

// `c_unbounded` takes the bounds away from the same copy, so this form cannot be checked with it.
#[cfg(not(feature = "c_unbounded"))]
#[test]
fn a_lent_view_works_and_keeps_each_rank_once() {
    crate::has_todays_bounds::<OuterQueue>();
    let mut owner = OuterQueue::default();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut owner);
    for pocket in [0, 1] {
        assert_eq!(owner.store.count(pocket), 1);
        assert_eq!(owner.queues[pocket].remembered_key_count(), 0);
    }
}

#[test]
fn a_copy_of_the_owner_shares_no_rank() {
    let mut owner = OuterQueue::default();
    let mut copy = owner.clone();
    copy.publish(0, "k", 9);
    copy.consume_all(0);
    assert_eq!(copy.publish(0, "k", 1), "Stale");
    assert_eq!(owner.publish(0, "k", 1), "NewKey");
}
