//! Question 9, layout (a): each record queue owns its rank memory. The crate does this today.

use crate::{Owner, name};
use record_queue::RecordQueue;

#[derive(Default)]
struct OuterQueue {
    queues: [RecordQueue<()>; 2],
}

impl Owner for OuterQueue {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String {
        let answer = self.queues[pocket].publish(key.to_owned(), rank, 0, ());
        name(answer.map(|result| result.outcome))
    }

    fn consume_all(&mut self, pocket: usize) {
        let queue = &mut self.queues[pocket];
        let held_set = hold_and_ack!(queue);
        queue.end(&held_set).unwrap();
    }
}

#[test]
fn layout_a_works_with_the_crate_as_it_is() {
    crate::has_todays_bounds::<OuterQueue>();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut OuterQueue::default());
}
