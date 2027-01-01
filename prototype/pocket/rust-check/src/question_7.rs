//! Question 7: `RecordQueue`, unchanged, behind a library trait like decision 0019's `PocketRecords`.

use crate::{Owner, name};
use record_queue::{PublishResult, RecordQueue, Refusal, ShedVersion};

/// At the level of rules: one method for each thing that a pocket asks of its records.
trait PocketRecords: Default {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64)
    -> Result<PublishResult<()>, Refusal>;
    fn hold_all_and_ack(&mut self);
    /// The held-set handle stays inside, so another store needs none.
    fn end(&mut self) -> Result<Vec<ShedVersion<()>>, Refusal>;
}

impl PocketRecords for RecordQueue<()> {
    fn publish(
        &mut self,
        key: &str,
        rank: i64,
        arrival: i64,
    ) -> Result<PublishResult<()>, Refusal> {
        Self::publish(self, key.to_owned(), rank, arrival, ())
    }

    fn hold_all_and_ack(&mut self) {
        hold_and_ack!(self);
    }

    fn end(&mut self) -> Result<Vec<ShedVersion<()>>, Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::HeldSetEnded)?;
        Self::end(self, &held_set)
    }
}

/// Stands in for a store that also writes a log: it wraps a `RecordQueue` and keeps its answers.
#[derive(Default)]
struct LoggedRecords {
    queue: RecordQueue<()>,
    log: Vec<String>,
}

impl PocketRecords for LoggedRecords {
    fn publish(
        &mut self,
        key: &str,
        rank: i64,
        arrival: i64,
    ) -> Result<PublishResult<()>, Refusal> {
        let answer = PocketRecords::publish(&mut self.queue, key, rank, arrival)?;
        self.log.push(format!("publish {key}@{rank}"));
        Ok(answer)
    }

    fn hold_all_and_ack(&mut self) {
        self.queue.hold_all_and_ack();
        self.log.push("hold and ack".to_owned());
    }

    fn end(&mut self) -> Result<Vec<ShedVersion<()>>, Refusal> {
        self.log.push("end".to_owned());
        PocketRecords::end(&mut self.queue)
    }
}

#[derive(Default)]
struct OuterQueue<R> {
    queues: [R; 2],
}

impl<R: PocketRecords> Owner for OuterQueue<R> {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String {
        name(
            self.queues[pocket]
                .publish(key, rank, 0)
                .map(|result| result.outcome),
        )
    }

    fn consume_all(&mut self, pocket: usize) {
        self.queues[pocket].hold_all_and_ack();
        self.queues[pocket].end().unwrap();
    }
}

#[test]
fn record_queue_fits_a_trait_at_the_level_of_rules() {
    crate::has_todays_bounds::<OuterQueue<RecordQueue<()>>>();
    crate::a_key_that_left_is_judged_by_its_own_pocket(
        &mut OuterQueue::<RecordQueue<()>>::default(),
    );
}

#[test]
fn a_second_store_fits_it_by_wrapping_a_record_queue() {
    let mut owner = OuterQueue::<LoggedRecords>::default();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut owner);
    let log = [
        "publish k@5",
        "hold and ack",
        "end",
        "publish k@4",
        "publish k@6",
    ];
    assert_eq!(owner.queues[0].log, log);
}

/// A second store that wraps nothing has to make the answers itself.
#[cfg(feature = "q7_own_answers")]
fn a_new_answer() -> PublishResult<()> {
    PublishResult {
        outcome: record_queue::PublishOutcome::NewKey,
        shed: None,
    }
}

/// If the trait showed the handle, such a store would have to make that too.
#[cfg(feature = "q7_own_held_set")]
fn a_new_held_set() -> record_queue::HeldSet {
    record_queue::HeldSet::new(&std::sync::Arc::new(()), 0)
}

/// The trait that decision 0019 was written for took single steps, and the queue above applied the
/// rules. It asked for the rank and the position of any record. `RecordQueue` shows neither for a queued
/// record, and no position for a held one.
#[cfg(feature = "q7_steps")]
mod steps {
    use record_queue::RecordQueue;

    trait PocketRecordSteps {
        fn lookup_held(&self, key: &str) -> Option<(i64, i64)>;
        fn lookup_queued(&self, key: &str) -> Option<(i64, i64)>;
    }

    impl PocketRecordSteps for RecordQueue<()> {
        fn lookup_held(&self, key: &str) -> Option<(i64, i64)> {
            let held = self
                .held_records()
                .into_iter()
                .find(|held| held.key == key)?;
            Some((held.rank, held.position))
        }

        fn lookup_queued(&self, key: &str) -> Option<(i64, i64)> {
            self.records
                .get(key)
                .map(|record| (record.version.rank, record.position))
        }
    }
}
