//! Question 9, layout (a): each record queue owns its rank memory. The crate does this today.

use crate::{Outcome, Owner, Refusal};
use record_queue::RecordQueue;

#[derive(Default)]
struct OuterQueue {
    queues: [RecordQueue<()>; 2],
}

impl Owner for OuterQueue {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> Result<Outcome, Refusal> {
        self.queues[pocket]
            .publish(key.to_owned(), rank, 0, ())
            .map(|answer| answer.outcome)
    }

    fn consume_all(&mut self, pocket: usize) {
        let queue = &mut self.queues[pocket];
        queue.pull(None).unwrap();
        let held_set = queue.open_held_set().unwrap();
        for held in queue.held_records() {
            queue.ack(&held_set, &held.key).unwrap();
        }
        queue.end(&held_set).unwrap();
    }
}

#[test]
fn layout_a_works_as_the_crate_is() {
    crate::has_todays_bounds::<OuterQueue>();
    crate::a_key_that_left_is_judged_by_its_own_pocket(OuterQueue::default());
}
