//! Question 7: a library trait like decision 0019's `PocketRecords`, at the level of rules.
//!
//! The trait has answer types of its own. `RecordQueue`, unchanged, fits it by copying the public fields
//! of its answers, and so does a store that wraps nothing. Payloads are left out.

use crate::{Owner, name};
use record_queue::{
    HeldView, Mark, PublishOutcome, PublishResult, PullOutcome, RecordQueue, Refusal, ShedReason,
    ShedVersion,
};
use std::cmp::Ordering;
use std::collections::BTreeMap;

/// One method for each thing that a pocket asks of its records. The held-set handle stays inside,
/// because the outer queue has already checked the lease. The note of a nack is the time.
trait PocketRecords: Default {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Result<Published, Refusal>;
    /// Holds more records, and opens the held set if none is open.
    fn pull(&mut self, limit: i64) -> Result<Vec<Held>, Refusal>;
    fn ack(&mut self, key: &str) -> Result<(), Refusal>;
    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal>;
    fn end(&mut self) -> Result<Vec<Shed>, Refusal>;
    /// This and `has_open_hold` tell a pocket if it is queued, held or idle.
    fn is_empty(&self) -> bool;
    fn has_open_hold(&self) -> bool;
}

struct Published {
    outcome: PublishOutcome,
    shed: Option<Shed>,
}

#[derive(Debug, PartialEq)]
struct Held {
    key: String,
    rank: i64,
}

#[derive(Debug, PartialEq)]
struct Shed {
    key: String,
    rank: i64,
    reason: ShedReason,
    nacked_at: Option<i64>,
}

// The unchanged crate. Its own answer types fit only by this copy: see `new_answers` below.

type Records = RecordQueue<(), i64>;

impl From<HeldView<()>> for Held {
    fn from(held: HeldView<()>) -> Self {
        Self {
            key: held.key,
            rank: held.rank,
        }
    }
}

impl From<ShedVersion<(), i64>> for Shed {
    fn from(shed: ShedVersion<(), i64>) -> Self {
        Self {
            key: shed.key,
            rank: shed.rank,
            reason: shed.reason,
            nacked_at: shed.note,
        }
    }
}

impl PocketRecords for Records {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Result<Published, Refusal> {
        let PublishResult { outcome, shed, .. } =
            Self::publish(self, key.to_owned(), rank, arrival, ())?;
        Ok(Published {
            outcome,
            shed: shed.map(Shed::from),
        })
    }

    fn pull(&mut self, limit: i64) -> Result<Vec<Held>, Refusal> {
        let records = if let Some(held_set) = self.open_held_set() {
            self.pull_more(&held_set, Some(limit))?
        } else if let PullOutcome::Held { records, .. } = Self::pull(self, Some(limit))? {
            records
        } else {
            Vec::new()
        };
        Ok(records.into_iter().map(Held::from).collect())
    }

    fn ack(&mut self, key: &str) -> Result<(), Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::RecordNotHeld)?;
        Self::ack(self, &held_set, key)
    }

    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::RecordNotHeld)?;
        Self::nack(self, &held_set, key, Some(nacked_at))
    }

    fn end(&mut self) -> Result<Vec<Shed>, Refusal> {
        let held_set = self.open_held_set().ok_or(Refusal::HeldSetEnded)?;
        Ok(Self::end(self, &held_set)?
            .into_iter()
            .map(Shed::from)
            .collect())
    }

    fn is_empty(&self) -> bool {
        Self::is_empty(self)
    }

    fn has_open_hold(&self) -> bool {
        self.open_held_set().is_some()
    }
}

// A store that wraps a `RecordQueue` and writes a log of the calls that worked.

#[derive(Default)]
struct LoggedRecords {
    queue: Records,
    log: Vec<String>,
}

impl LoggedRecords {
    fn logged<T>(&mut self, answer: Result<T, Refusal>, entry: String) -> Result<T, Refusal> {
        if answer.is_ok() {
            self.log.push(entry);
        }
        answer
    }
}

impl PocketRecords for LoggedRecords {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Result<Published, Refusal> {
        let answer = PocketRecords::publish(&mut self.queue, key, rank, arrival);
        self.logged(answer, format!("publish {key}@{rank}"))
    }

    fn pull(&mut self, limit: i64) -> Result<Vec<Held>, Refusal> {
        let answer = PocketRecords::pull(&mut self.queue, limit);
        self.logged(answer, format!("pull {limit}"))
    }

    fn ack(&mut self, key: &str) -> Result<(), Refusal> {
        let answer = PocketRecords::ack(&mut self.queue, key);
        self.logged(answer, format!("ack {key}"))
    }

    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal> {
        let answer = PocketRecords::nack(&mut self.queue, key, nacked_at);
        self.logged(answer, format!("nack {key} at {nacked_at}"))
    }

    fn end(&mut self) -> Result<Vec<Shed>, Refusal> {
        let answer = PocketRecords::end(&mut self.queue);
        self.logged(answer, "end".to_owned())
    }

    fn is_empty(&self) -> bool {
        self.queue.is_empty()
    }

    fn has_open_hold(&self) -> bool {
        self.queue.has_open_hold()
    }
}

// A store that wraps nothing, and so repeats the rules of `record-queue.allium`.

#[derive(Default)]
struct SeparateStore {
    rows: BTreeMap<String, Row>,
    last_ranks: BTreeMap<String, i64>,
}

struct Row {
    rank: i64,
    position: i64,
    hold: Option<Hold>,
}

struct Hold {
    rank: i64,
    mark: Mark,
    nacked_at: Option<i64>,
    deferred_position: Option<i64>,
}

impl SeparateStore {
    /// The keys of the held rows, or of the queued ones, oldest first.
    fn keys(&self, held: bool) -> Vec<String> {
        let mut rows: Vec<_> = self
            .rows
            .iter()
            .filter(|(_, row)| row.hold.is_some() == held)
            .collect();
        rows.sort_by_key(|(_, row)| row.position);
        rows.into_iter().map(|(key, _)| key.clone()).collect()
    }

    fn mark(&mut self, key: &str, mark: Mark, nacked_at: Option<i64>) -> Result<(), Refusal> {
        let hold = self.rows.get_mut(key).and_then(|row| row.hold.as_mut());
        let hold = hold.ok_or(Refusal::RecordNotHeld)?;
        if hold.mark == Mark::Unsettled {
            (hold.mark, hold.nacked_at) = (mark, nacked_at);
        }
        if hold.mark == mark {
            Ok(())
        } else {
            Err(Refusal::MarkConflict)
        }
    }
}

impl PocketRecords for SeparateStore {
    fn publish(&mut self, key: &str, rank: i64, arrival: i64) -> Result<Published, Refusal> {
        let shed = |rank, reason| {
            Some(Shed {
                key: key.to_owned(),
                rank,
                reason,
                nacked_at: None,
            })
        };
        let row = self.rows.get_mut(key);
        let newest = row
            .as_ref()
            .map(|row| row.rank)
            .or_else(|| self.last_ranks.get(key).copied());
        match newest.map(|newest| rank.cmp(&newest)) {
            Some(Ordering::Equal) => return Err(Refusal::EqualRank),
            Some(Ordering::Less) => {
                let shed = shed(rank, ShedReason::Stale);
                return Ok(Published {
                    outcome: PublishOutcome::Stale,
                    shed,
                });
            }
            _ => {}
        }
        let Some(row) = row else {
            self.rows.insert(
                key.to_owned(),
                Row {
                    rank,
                    position: arrival,
                    hold: None,
                },
            );
            return Ok(Published {
                outcome: PublishOutcome::NewKey,
                shed: None,
            });
        };
        let replaced = std::mem::replace(&mut row.rank, rank);
        let shed = match &mut row.hold {
            Some(Hold {
                deferred_position: first @ None,
                ..
            }) => {
                *first = Some(arrival);
                None
            }
            _ => shed(replaced, ShedReason::Superseded),
        };
        Ok(Published {
            outcome: PublishOutcome::Superseded,
            shed,
        })
    }

    fn pull(&mut self, limit: i64) -> Result<Vec<Held>, Refusal> {
        let limit = usize::try_from(limit).unwrap_or(0);
        let keys = self.keys(false).into_iter().take(limit);
        Ok(keys
            .map(|key| {
                let row = self.rows.get_mut(&key).unwrap();
                let (rank, mark) = (row.rank, Mark::Unsettled);
                row.hold = Some(Hold {
                    rank,
                    mark,
                    nacked_at: None,
                    deferred_position: None,
                });
                Held { key, rank }
            })
            .collect())
    }

    fn ack(&mut self, key: &str) -> Result<(), Refusal> {
        self.mark(key, Mark::Acked, None)
    }

    fn nack(&mut self, key: &str, nacked_at: i64) -> Result<(), Refusal> {
        self.mark(key, Mark::Nacked, Some(nacked_at))
    }

    fn end(&mut self) -> Result<Vec<Shed>, Refusal> {
        if !self.has_open_hold() {
            return Err(Refusal::HeldSetEnded);
        }
        let mut shed = Vec::new();
        for key in self.keys(true) {
            let row = self.rows.get_mut(&key).unwrap();
            let hold = row.hold.take().unwrap();
            let reason = match (hold.mark, hold.deferred_position) {
                (Mark::Unsettled, None) => continue,
                (Mark::Unsettled, Some(_)) => Some(ShedReason::Superseded),
                (mark, deferred_position) => {
                    if let Some(position) = deferred_position {
                        row.position = position;
                    } else {
                        self.rows.remove(&key);
                        self.last_ranks.insert(key.clone(), hold.rank);
                    }
                    (mark == Mark::Nacked).then_some(ShedReason::Nacked)
                }
            };
            shed.extend(reason.map(|reason| {
                let Hold {
                    rank, nacked_at, ..
                } = hold;
                Shed {
                    key,
                    rank,
                    reason,
                    nacked_at,
                }
            }));
        }
        Ok(shed)
    }

    fn is_empty(&self) -> bool {
        self.rows.is_empty()
    }

    fn has_open_hold(&self) -> bool {
        self.rows.values().any(|row| row.hold.is_some())
    }
}

// The same checks for all three.

#[derive(Default)]
struct OuterQueue<R> {
    queues: [R; 2],
}

impl<R: PocketRecords> Owner for OuterQueue<R> {
    fn publish(&mut self, pocket: usize, key: &str, rank: i64) -> String {
        name(
            self.queues[pocket]
                .publish(key, rank, 0)
                .map(|answer| answer.outcome),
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

/// Two pulls in one hold, each mark with and without a newer version behind it, and the order after.
fn a_hold_works(mut records: impl PocketRecords) {
    let keys = |held: Vec<Held>| held.into_iter().map(|held| held.key).collect::<String>();
    for (arrival, key) in (0..).zip(["a", "b", "c", "d", "e", "f"]) {
        records.publish(key, 1, arrival).unwrap();
    }
    assert_eq!(records.ack("a"), Err(Refusal::RecordNotHeld));
    assert_eq!(records.end(), Err(Refusal::HeldSetEnded));
    assert!(!records.has_open_hold());
    assert_eq!(keys(records.pull(1).unwrap()), "a");
    assert_eq!(keys(records.pull(9).unwrap()), "bcdef");
    assert!(records.has_open_hold());
    for (acked, nacked) in [("a", "c"), ("b", "d")] {
        records.ack(acked).unwrap();
        records.nack(nacked, 7).unwrap();
    }
    records.nack("d", 8).unwrap(); // the first nack stands
    assert_eq!(records.ack("d"), Err(Refusal::MarkConflict));
    // A newer version waits behind an acked, a nacked and an unmarked one. A third replaces the last.
    for (arrival, key) in (6..).zip(["d", "b", "f"]) {
        assert!(records.publish(key, 2, arrival).unwrap().shed.is_none());
    }
    assert_eq!(records.publish("f", 3, 9).unwrap().shed.unwrap().rank, 2);
    let shed = |key: &str, reason, nacked_at| Shed {
        key: key.to_owned(),
        rank: 1,
        reason,
        nacked_at,
    };
    assert_eq!(
        records.end().unwrap(),
        [
            shed("c", ShedReason::Nacked, Some(7)),
            shed("d", ShedReason::Nacked, Some(7)),
            shed("f", ShedReason::Superseded, None),
        ]
    );
    // e and f kept their places. d and b stand where their newer versions arrived.
    assert_eq!(keys(records.pull(9).unwrap()), "efdb");
    for key in ["e", "f", "d", "b"] {
        records.ack(key).unwrap();
    }
    assert!(!records.is_empty());
    assert_eq!(records.end().unwrap(), []);
    assert!(records.is_empty());
}

fn fits<R: PocketRecords>() {
    crate::a_key_that_left_is_judged_by_its_own_pocket(&mut OuterQueue::<R>::default());
    a_hold_works(R::default());
}

#[test]
fn the_unchanged_record_queue_fits_the_trait() {
    crate::has_todays_bounds::<OuterQueue<Records>>();
    fits::<Records>();
}

#[test]
fn a_store_that_wraps_nothing_fits_the_same_trait() {
    crate::has_todays_bounds::<OuterQueue<SeparateStore>>();
    fits::<SeparateStore>();
}

#[test]
fn a_store_that_wraps_a_record_queue_fits_it_and_logs_what_worked() {
    fits::<LoggedRecords>();
    let mut records = LoggedRecords::default();
    records.publish("k", 5, 0).unwrap();
    assert!(records.publish("k", 5, 0).is_err());
    assert!(records.ack("k").is_err());
    records.pull(1).unwrap();
    records.ack("k").unwrap();
    records.end().unwrap();
    assert_eq!(records.log, ["publish k@5", "pull 1", "ack k", "end"]);
}

/// Why the trait needs answer types of its own: nobody else can build those of the crate.
#[cfg(feature = "q7_own_answers")]
fn new_answers() -> (PublishResult<()>, HeldView<()>, ShedVersion<()>) {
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

/// Why it hides the handle: nobody else can make one.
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
