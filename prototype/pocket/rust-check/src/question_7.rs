//! Question 7: `RecordQueue`, unchanged, behind a library trait like decision 0019's `PocketRecords`.

use crate::{Owner, name};
use record_queue::{HeldView, PublishResult, PullOutcome, RecordQueue, Refusal, ShedVersion};

/// The payload is empty, and the note of a nack is the time that the outer queue gives.
type Records = RecordQueue<(), i64>;
type Published = Result<PublishResult<(), i64>, Refusal>;
type Ended = Result<Vec<ShedVersion<(), i64>>, Refusal>;

/// At the level of rules: one method for each thing that a pocket asks of its records. The held-set
/// handle stays inside, because the outer queue has already checked the lease.
trait PocketRecords: Default {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Published;
    /// Holds more records, and opens the held set if none is open.
    fn pull(&mut self, limit: i64) -> Result<Vec<HeldView<()>>, Refusal>;
    fn ack(&mut self, key: &str) -> Result<(), Refusal>;
    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal>;
    fn end(&mut self) -> Ended;
}

impl PocketRecords for Records {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Published {
        Self::publish(self, key.to_owned(), rank, arrival, ())
    }

    fn pull(&mut self, limit: i64) -> Result<Vec<HeldView<()>>, Refusal> {
        if let Some(held_set) = self.open_held_set() {
            return self.pull_more(&held_set, Some(limit));
        }
        Ok(match Self::pull(self, Some(limit))? {
            PullOutcome::Held { records, .. } => records,
            _ => Vec::new(),
        })
    }

    fn ack(&mut self, key: &str) -> Result<(), Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::RecordNotHeld)?;
        Self::ack(self, &held_set, key)
    }

    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::RecordNotHeld)?;
        Self::nack(self, &held_set, key, Some(nacked_at))
    }

    fn end(&mut self) -> Ended {
        let held_set = self.open_held_set().ok_or(Refusal::HeldSetEnded)?;
        Self::end(self, &held_set)
    }
}

/// Stands in for a store that also writes a log: it wraps a `RecordQueue` and keeps its answers.
#[derive(Default)]
struct LoggedRecords {
    queue: Records,
    log: Vec<String>,
}

impl PocketRecords for LoggedRecords {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Published {
        let answer = PocketRecords::publish(&mut self.queue, key, rank, arrival)?;
        self.log.push(format!("publish {key}@{rank}"));
        Ok(answer)
    }

    fn pull(&mut self, limit: i64) -> Result<Vec<HeldView<()>>, Refusal> {
        self.log.push(format!("pull {limit}"));
        PocketRecords::pull(&mut self.queue, limit)
    }

    fn ack(&mut self, key: &str) -> Result<(), Refusal> {
        self.log.push(format!("ack {key}"));
        PocketRecords::ack(&mut self.queue, key)
    }

    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal> {
        self.log.push(format!("nack {key} at {nacked_at}"));
        PocketRecords::nack(&mut self.queue, key, nacked_at)
    }

    fn end(&mut self) -> Ended {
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
        let records = &mut self.queues[pocket];
        for held in records.pull(10).unwrap() {
            records.ack(&held.key).unwrap();
        }
        records.end().unwrap();
    }
}

/// Two pulls in one hold, a nack with its time, and an unmarked record that stays.
fn a_hold_works_through_the_trait(mut records: impl PocketRecords) {
    records.publish("k", 1, 0).unwrap();
    records.publish("j", 1, 1).unwrap();
    assert_eq!(records.ack("k"), Err(Refusal::RecordNotHeld));
    let keys = |held: Vec<HeldView<()>>| held.into_iter().map(|held| held.key).collect::<Vec<_>>();
    assert_eq!(keys(records.pull(1).unwrap()), ["k"]);
    assert_eq!(keys(records.pull(5).unwrap()), ["j"]);
    records.nack("k", 7).unwrap();
    let shed = records.end().unwrap();
    assert_eq!(
        (shed.len(), shed[0].key.as_str(), shed[0].note),
        (1, "k", Some(7))
    );
    assert_eq!(keys(records.pull(5).unwrap()), ["j"]);
}

#[test]
fn record_queue_fits_a_trait_at_the_level_of_rules() {
    crate::has_todays_bounds::<OuterQueue<Records>>();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut OuterQueue::<Records>::default());
    a_hold_works_through_the_trait(Records::default());
}

#[test]
fn a_second_store_fits_it_by_wrapping_a_record_queue() {
    let mut owner = OuterQueue::<LoggedRecords>::default();
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut owner);
    let log = [
        "publish k@5",
        "pull 10",
        "ack k",
        "end",
        "publish k@4",
        "publish k@6",
    ];
    assert_eq!(owner.queues[0].log, log);
    a_hold_works_through_the_trait(LoggedRecords::default());
}

/// A second store that wraps nothing has to make the answers itself.
#[cfg(feature = "q7_own_answers")]
fn new_answers() -> (PublishResult<()>, HeldView<()>, ShedVersion<()>) {
    use record_queue::{Mark, PublishOutcome, ShedReason};
    let (key, rank, payload) = (String::new(), 0, ());
    let held = HeldView {
        key: key.clone(),
        rank,
        payload,
        mark: Mark::Unsettled,
    };
    let shed = ShedVersion {
        key,
        rank,
        payload,
        reason: ShedReason::Nacked,
        note: None,
    };
    (
        PublishResult {
            outcome: PublishOutcome::NewKey,
            shed: None,
        },
        held,
        shed,
    )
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
