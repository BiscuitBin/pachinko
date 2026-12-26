//! A queue that checks itself: the invariants after every message, and what each message
//! promises of the state it leaves.

use std::sync::{Mutex, PoisonError};
use std::time::Duration;

use tokio::time;
use uuid::Uuid;

use crate::queue::shed::Reason;
use crate::queue::{
    Batch, Config, Mark, PocketFate, PublishOutcome, PullOutcome, Queue, RecordName, Refusal,
    TickReport,
};

pub(super) const LEASE_TTL: u64 = 1_000;
pub(super) const SHED_TTL: u64 = 10_000;

pub(super) const CONFIG: Config = Config {
    lease_ttl_ms: 1_000,
    max_consecutive_expiries: 3,
    max_pull_batch: 100,
    superseded_ttl_ms: 10_000,
    dead_letter_ttl_ms: 10_000,
};

pub(super) struct Checked {
    pub(super) queue: Queue,
    /// The specification's `last_lease_id`.
    last_lease_id: Mutex<Uuid>,
}

impl Checked {
    pub(super) fn new(config: Config) -> Self {
        Self {
            queue: Queue::start(config).unwrap(),
            last_lease_id: Mutex::new(Uuid::nil()),
        }
    }

    /// Publishes a version whose payload is its name and rank.
    pub(super) fn publish(
        &self,
        pocket_key: &str,
        record_key: &str,
        rank: i64,
    ) -> Result<PublishOutcome, Refusal> {
        let name = RecordName::new(pocket_key.to_owned(), record_key.to_owned())?;
        let payload = format!("{record_key}@{rank}").into_bytes();
        self.refused_changes_nothing(|queue| queue.publish(name, rank, payload))
    }

    pub(super) fn pull(&self, consumer_id: &str, limit: i64) -> PullOutcome {
        let had_lease = self.queue.lease(consumer_id).is_some();
        let before = self.snapshot();
        let outcome = self.step(|queue| queue.pull(consumer_id, limit));
        match &outcome {
            PullOutcome::Batch(batch) if !had_lease => self.lease_id_is_new(batch.lease_id),
            PullOutcome::Batch(_) => {}
            PullOutcome::NoPocketAvailable | PullOutcome::NothingClaimed => {
                assert_eq!(
                    self.snapshot(),
                    before,
                    "a pull that finds nothing changed it"
                );
            }
        }
        outcome
    }

    /// Pulls where there must be a batch, and writes it as `pocket: key@rank key@rank`.
    pub(super) fn batch(&self, consumer_id: &str, limit: i64) -> (Uuid, String) {
        let PullOutcome::Batch(batch) = self.pull(consumer_id, limit) else {
            panic!("no batch for {consumer_id}");
        };
        (batch.lease_id, batch_text(&batch))
    }

    pub(super) fn ack(
        &self,
        consumer_id: &str,
        lease_id: Uuid,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<u64, Refusal> {
        self.refused_changes_nothing(|queue| {
            queue.ack(consumer_id, lease_id, pocket_key, record_key)
        })
    }

    pub(super) fn nack(
        &self,
        consumer_id: &str,
        lease_id: Uuid,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<u64, Refusal> {
        self.refused_changes_nothing(|queue| {
            queue.nack(consumer_id, lease_id, pocket_key, record_key)
        })
    }

    pub(super) fn renew(&self, consumer_id: &str, lease_id: Uuid) -> Result<u64, Refusal> {
        self.refused_changes_nothing(|queue| queue.renew(consumer_id, lease_id))
    }

    pub(super) fn release(&self, consumer_id: &str, lease_id: Uuid) -> Result<PocketFate, Refusal> {
        self.refused_changes_nothing(|queue| queue.release(consumer_id, lease_id))
    }

    /// Ticks, and checks `TickDrains`: nothing is due at the tick's time once it ends.
    pub(super) fn tick(&self) -> TickReport {
        let report = self.step(Queue::tick);
        let state = self.queue.state();
        let latest = state.clock.latest();
        assert!(state.leases.values().all(|lease| lease.expires_at > latest));
        assert!(
            state
                .shed
                .superseded
                .iter()
                .all(|entry| entry.expires_at > latest)
        );
        assert!(
            state
                .shed
                .dead_letters
                .iter()
                .all(|letter| letter.expires_at > latest)
        );
        report
    }

    /// Lets a lease time out: moves time to just past every `expires_at` and ticks.
    pub(super) async fn lapse(&self) -> TickReport {
        advance(LEASE_TTL).await;
        self.tick()
    }

    /// The held set as the lease read shows it: `key@rank mark, key@rank mark`.
    pub(super) fn held(&self, consumer_id: &str) -> String {
        let view = self.queue.lease(consumer_id).unwrap();
        let records = view.records.iter().map(|(version, mark)| {
            let mark = match mark {
                Mark::Unsettled => "unsettled",
                Mark::Acked => "acked",
                Mark::Nacked(_) => "nacked",
            };
            format!("{} {mark}", String::from_utf8_lossy(&version.payload))
        });
        records.collect::<Vec<_>>().join(", ")
    }

    /// The superseded records, in the order they were shed: `pocket/key@rank reason`.
    pub(super) fn superseded(&self) -> Vec<String> {
        let state = self.queue.state();
        let entries = state.shed.superseded.iter().map(|entry| {
            let reason = match entry.reason {
                Reason::Superseded => "superseded",
                Reason::Stale => "stale",
            };
            let payload = String::from_utf8_lossy(&entry.version.payload);
            format!("{}/{payload} {reason}", entry.pocket_key)
        });
        entries.collect()
    }

    /// The dead letters, in the order they were created: `pocket/key@rank consumer`.
    pub(super) fn dead_letters(&self) -> Vec<String> {
        let state = self.queue.state();
        let letters = state.shed.dead_letters.iter().map(|letter| {
            let payload = String::from_utf8_lossy(&letter.version.payload);
            format!("{}/{payload} {}", letter.pocket_key, letter.nacked_by)
        });
        letters.collect()
    }

    pub(super) fn latest(&self) -> u64 {
        self.queue.state().clock.latest()
    }

    /// Applies one message, then checks the invariants and `TimeNeverDecreases`.
    fn step<T>(&self, message: impl FnOnce(&Queue) -> T) -> T {
        let latest = self.latest();
        let answer = message(&self.queue);
        self.queue.state().check_invariants();
        assert!(self.latest() >= latest, "TimeNeverDecreases");
        answer
    }

    /// `PublishRefusals` and `LeaseActionRefusals`: a refused action changes nothing, the
    /// queue's time included.
    fn refused_changes_nothing<T>(
        &self,
        message: impl FnOnce(&Queue) -> Result<T, Refusal>,
    ) -> Result<T, Refusal> {
        let before = self.snapshot();
        let answer = self.step(message);
        if answer.is_err() {
            assert_eq!(self.snapshot(), before, "a refusal changed the queue");
        }
        answer
    }

    /// `LeaseIdsNeverReused` and `LeaseIdsBelowLast`: a version 7 id above every one before it.
    fn lease_id_is_new(&self, lease_id: Uuid) {
        let mut last = self
            .last_lease_id
            .lock()
            .unwrap_or_else(PoisonError::into_inner);
        assert_eq!(lease_id.get_version_num(), 7);
        assert!(lease_id > *last, "{lease_id} is not above {last}");
        *last = lease_id;
    }

    fn snapshot(&self) -> String {
        format!("{:?}", self.queue.state())
    }
}

pub(super) fn batch_text(batch: &Batch) -> String {
    let records = batch.records.iter().map(|version| {
        assert_eq!(
            version.payload,
            format!("{}@{}", version.record_key, version.rank).into_bytes()
        );
        format!(" {}@{}", version.record_key, version.rank)
    });
    format!("{}:{}", batch.pocket_key, records.collect::<String>())
}

pub(super) async fn advance(ms: u64) {
    time::advance(Duration::from_millis(ms)).await;
}
