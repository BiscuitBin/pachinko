//! PROTOTYPE, throwaway. Which layouts of questions 7 and 9 compile against `record-queue`.
//!
//! It builds no pocket and decides nothing. In each layout one owner holds two record queues and
//! whatever remembers their ranks, with no mutex, and the same scenario runs on all of them. What
//! does not compile sits behind a feature, and `check.sh` shows that it fails for the stated reason.
//!
//! Layout (a) is the one that the maintainer chose on 2027-01-01. It needs only `record-queue`, which is
//! the real crate, unchanged. `record-queue-open` is a copy with the changes that layout (c) asks for.
//!
//! Everything here is test code, so `cargo check` needs `--all-targets`. Without it the crate is empty.

#![cfg(test)]

use std::fmt::Debug;
use std::panic::{RefUnwindSafe, UnwindSafe};

/// Pulls everything from a queue of either crate and acks it. Returns the held set.
macro_rules! hold_and_ack {
    ($queue:expr) => {{
        $queue.pull(None).unwrap();
        let held_set = $queue.open_held_set().unwrap();
        for held in $queue.held_records() {
            $queue.ack(&held_set, &held.key).unwrap();
        }
        held_set
    }};
}

mod layout_a;
mod layout_b;
mod layout_c_lent;
mod layout_c_stored;
mod panicking_drop;
mod question_7;
mod store;

/// One owner of two record queues. `pocket` is 0 or 1.
trait Owner {
    /// Returns the outcome or the refusal, by name.
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String;
    /// Holds everything, acks it and ends the hold.
    fn consume_all(&mut self, pocket: usize);
}

fn name<O: Debug, R: Debug>(answer: Result<O, R>) -> String {
    match answer {
        Ok(outcome) => format!("{outcome:?}"),
        Err(refusal) => format!("{refusal:?}"),
    }
}

/// The bounds that `record-queue` tests its queue for today.
const fn has_todays_bounds<T: Send + Sync + UnwindSafe + RefUnwindSafe>() {}

/// Scenario 10 in one pocket, while the other one shows that it shares no rank.
fn a_key_that_left_is_judged_by_its_own_pocket(owner: &mut impl Owner) {
    assert_eq!(owner.publish(0, "k", 5), "NewKey");
    owner.consume_all(0);
    assert_eq!(owner.publish(0, "k", 4), "Stale");
    assert_eq!(owner.publish(0, "k", 5), "EqualRank");
    assert_eq!(owner.publish(1, "k", 3), "NewKey");
    owner.consume_all(1);
    assert_eq!(owner.publish(1, "k", 4), "NewKey");
    assert_eq!(owner.publish(0, "k", 6), "NewKey");
}
