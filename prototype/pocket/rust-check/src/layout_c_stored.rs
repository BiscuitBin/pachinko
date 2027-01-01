//! Question 9, layout (c): one store, and each record queue stores a view of it.
//!
//! Every form here uses `with_memory` and the public `RankMemory` of the copy. With no mutex, none
//! compiles with the bounds that the crate has today.

#[cfg(any(feature = "c_stored_rc", feature = "c_unbounded"))]
mod shared {
    use crate::store::Store;
    use record_queue_open::RankMemory;
    use std::cell::RefCell;
    use std::rc::Rc;

    #[derive(Debug)]
    pub struct View {
        pub store: Rc<RefCell<Store>>,
        pub pocket: usize,
    }

    // With today's bounds: `Rc` is not `Send`.
    impl RankMemory for View {
        fn last_rank(&self, key: &str) -> Option<i64> {
            self.store.borrow().last_rank(self.pocket, key)
        }

        fn remember(&mut self, key: &str, rank: i64) {
            self.store.borrow_mut().remember(self.pocket, key, rank);
        }

        fn count(&self) -> usize {
            self.store.borrow().count(self.pocket)
        }

        fn boxed_clone(&self) -> Box<dyn RankMemory> {
            // The trait promises a copy that shares nothing. This one shares the store. A deep copy
            // would keep the promise, and then each copied queue would have a store of its own.
            let (store, pocket) = (Rc::clone(&self.store), self.pocket);
            Box::new(Self { store, pocket })
        }
    }
}

#[cfg(feature = "c_stored_arc")]
mod shared_by_arc {
    use crate::store::Store;
    use record_queue_open::RankMemory;
    use std::cell::RefCell;
    use std::sync::Arc;

    #[derive(Debug)]
    struct View {
        store: Arc<RefCell<Store>>,
        pocket: usize,
    }

    // `Arc` does not help: `RefCell` is not `Sync`.
    impl RankMemory for View {
        fn last_rank(&self, key: &str) -> Option<i64> {
            self.store.borrow().last_rank(self.pocket, key)
        }

        fn remember(&mut self, key: &str, rank: i64) {
            self.store.borrow_mut().remember(self.pocket, key, rank);
        }

        fn count(&self) -> usize {
            self.store.borrow().count(self.pocket)
        }

        fn boxed_clone(&self) -> Box<dyn RankMemory> {
            let (store, pocket) = (Arc::clone(&self.store), self.pocket);
            Box::new(Self { store, pocket })
        }
    }
}

#[cfg(feature = "c_stored_mut")]
mod borrowed {
    use crate::store::Store;
    use record_queue_open::{RankMemory, RecordQueue};

    #[derive(Debug)]
    struct View<'a> {
        store: &'a mut Store,
        pocket: usize,
    }

    impl RankMemory for View<'_> {
        fn last_rank(&self, key: &str) -> Option<i64> {
            self.store.last_rank(self.pocket, key)
        }

        fn remember(&mut self, key: &str, rank: i64) {
            self.store.remember(self.pocket, key, rank);
        }

        fn count(&self) -> usize {
            self.store.count(self.pocket)
        }

        fn boxed_clone(&self) -> Box<dyn RankMemory> {
            unimplemented!("an owned copy of these ranks could do, a second view could not")
        }
    }

    #[test]
    fn two_queues_cannot_both_store_the_one_mutable_borrow() {
        let store: &'static mut Store = Box::leak(Box::default());
        let first = View {
            store: &mut *store,
            pocket: 0,
        };
        let second = View {
            store: &mut *store,
            pocket: 1,
        };
        let _first: RecordQueue<()> = RecordQueue::with_memory(Box::new(first));
        let _second: RecordQueue<()> = RecordQueue::with_memory(Box::new(second));
    }
}

/// What compiles once `RecordQueue` gives up today's bounds.
#[cfg(feature = "c_unbounded")]
mod unbounded {
    use super::shared::View;
    use crate::store::Store;
    use crate::{Owner, name};
    use record_queue_open::RecordQueue;
    use std::cell::RefCell;
    use std::rc::Rc;

    struct OuterQueue {
        queues: [RecordQueue<()>; 2],
        store: Rc<RefCell<Store>>,
    }

    fn new() -> OuterQueue {
        let store = Rc::<RefCell<Store>>::default();
        let queues = [0, 1].map(|pocket| {
            let store = Rc::clone(&store);
            RecordQueue::with_memory(Box::new(View { store, pocket }))
        });
        OuterQueue { queues, store }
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
    fn a_stored_view_works_without_the_bounds() {
        let mut owner = new();
        crate::a_key_that_left_is_judged_by_its_own_pocket(&mut owner);
        assert_eq!(
            [0, 1].map(|pocket| owner.store.borrow().count(pocket)),
            [1, 1]
        );
    }

    #[test]
    fn a_copy_of_a_queue_then_shares_its_ranks() {
        let mut owner = new();
        let mut copy = owner.queues[0].clone();
        copy.publish("k".to_owned(), 9, 0, ()).unwrap();
        let held_set = hold_and_ack!(copy);
        copy.end(&held_set).unwrap();
        assert_eq!(owner.publish(0, "k", 1), "Stale"); // the original never saw k
    }

    /// An ordinary `tokio` task has to be `Send`, and so does everything that it owns.
    #[cfg(feature = "c_unbounded_send")]
    #[test]
    fn the_owner_can_move_to_a_spawned_task() {
        const fn is_send<T: Send>() {}
        is_send::<OuterQueue>();
    }
}
