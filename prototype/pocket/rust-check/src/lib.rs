//! PROTOTYPE, throwaway. Which layouts of questions 7 and 9 compile against `record-queue`.
//!
//! It builds no pocket and decides nothing. In each layout one owner holds two record queues and
//! whatever remembers their ranks, with no mutex, and the same test runs on all of them.

#![cfg(test)]

mod layout_a;

use record_queue::{PublishOutcome as Outcome, Refusal};

/// What one owner of two record queues does. `pocket` is 0 or 1.
trait Owner {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> Result<Outcome, Refusal>;
    /// Pulls everything, acks it and ends the hold, as a lease does that acks all its records.
    fn consume_all(&mut self, pocket: usize);
}

/// The bounds that `record-queue` tests its queue for today.
const fn has_todays_bounds<T: Send + Sync + std::panic::UnwindSafe + std::panic::RefUnwindSafe>() {}

/// Scenario 10 in one pocket, while the other one shows that it shares no rank.
fn a_key_that_left_is_judged_by_its_own_pocket(mut owner: impl Owner) {
    assert_eq!(owner.publish(0, "k", 5), Ok(Outcome::NewKey));
    owner.consume_all(0);
    assert_eq!(owner.publish(0, "k", 4), Ok(Outcome::Stale));
    assert_eq!(owner.publish(0, "k", 5), Err(Refusal::EqualRank));
    assert_eq!(owner.publish(1, "k", 4), Ok(Outcome::NewKey));
    owner.consume_all(1);
    assert_eq!(owner.publish(1, "k", 5), Ok(Outcome::NewKey));
    assert_eq!(owner.publish(0, "k", 6), Ok(Outcome::NewKey));
}
