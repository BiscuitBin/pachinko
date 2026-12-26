//! The queue: ranked records in pockets, handed out under exclusive leases.

use std::collections::{HashMap, VecDeque};
use std::num::NonZeroUsize;
use std::sync::{Mutex, MutexGuard};
use std::time::Duration;

use indexmap::{IndexMap, map::Entry};
use serde::Serialize;
use serde_json::value::RawValue;
use tokio::time::Instant;
use uuid::Uuid;

/// An in-memory work queue. Every message sees the leases that are active at the moment it arrives.
pub struct Queue {
    lease_ttl: Duration,
    state: Mutex<State>,
}

/// One version of a unit of work. The payload is kept byte for byte.
#[derive(Clone, Serialize)]
pub struct Record {
    pub record_key: String,
    pub rank: i64,
    pub payload: Box<RawValue>,
}

/// What became of a published record.
#[derive(Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Outcome {
    /// The pocket had no record with that key.
    Created,
    /// The record replaced a version of lower rank, in place.
    Superseded,
    /// The pocket already has that rank or a higher one; nothing changed.
    Stale,
}

/// The records one pull handed out, never empty, and the lease they are held under.
#[derive(Serialize)]
pub struct Batch {
    pub lease_id: Uuid,
    pub pocket_key: String,
    pub ttl_ms: u64,
    pub records: Vec<Record>,
}

/// Why the queue refused a message. A refused message changes nothing.
#[derive(Debug, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Refusal {
    /// The lease was never issued, or it has ended.
    LeaseNotActive,
    /// The lease was never handed that record, or has already acked it.
    RecordNotHeld,
}

impl Queue {
    /// An empty queue whose leases lapse `lease_ttl` after their last pull, ack or renew.
    pub fn new(lease_ttl: Duration) -> Self {
        Self {
            lease_ttl,
            state: Mutex::default(),
        }
    }

    /// Adds a record behind the others in its pocket, or supersedes a stored version of lower rank
    /// in place. A new pocket joins the back of the pocket order.
    pub fn publish(&self, pocket_key: String, record: Record) -> Outcome {
        let (mut state, _) = self.open();
        let State { pockets, order, .. } = &mut *state;
        let pocket = pockets.entry(pocket_key).or_insert_with_key(|key| {
            order.push_back(key.clone());
            Pocket::new()
        });
        match pocket.entry(record.record_key.clone()) {
            Entry::Vacant(slot) => {
                slot.insert(record);
                Outcome::Created
            }
            Entry::Occupied(mut stored) if record.rank > stored.get().rank => {
                stored.insert(record);
                Outcome::Superseded
            }
            Entry::Occupied(_) => Outcome::Stale,
        }
    }

    /// Hands out up to `limit` more records of the consumer's pocket, oldest first. When that pocket
    /// has no more to give, ends its lease and claims the front pocket of the pocket order.
    /// `None` means there is no work for this consumer anywhere.
    pub fn pull(&self, consumer_id: &str, limit: NonZeroUsize) -> Option<Batch> {
        let (mut state, expires_at) = self.open();
        let lease_id = state
            .continue_lease(consumer_id)
            .or_else(|| state.claim_front_pocket(consumer_id, expires_at))?;
        let (lease, pocket) = state.lease_and_pocket(lease_id)?;
        let records: Vec<Record> = pocket
            .values()
            .filter(|record| !lease.held.contains_key(&record.record_key))
            .take(limit.get())
            .cloned()
            .collect();
        for record in &records {
            lease.held.insert(record.record_key.clone(), record.rank);
        }
        lease.expires_at = expires_at;
        Some(Batch {
            lease_id,
            pocket_key: lease.pocket_key.clone(),
            ttl_ms: self.lease_ttl.as_millis() as u64,
            records,
        })
    }

    /// Finishes a held record and extends the lease. The record leaves the queue unless a newer
    /// version was published since it was handed out.
    pub fn ack(&self, lease_id: Uuid, record_key: &str) -> Result<(), Refusal> {
        let (mut state, expires_at) = self.open();
        let (lease, pocket) = state
            .lease_and_pocket(lease_id)
            .ok_or(Refusal::LeaseNotActive)?;
        let rank = lease
            .held
            .remove(record_key)
            .ok_or(Refusal::RecordNotHeld)?;
        if pocket[record_key].rank == rank {
            pocket.shift_remove(record_key);
        }
        lease.expires_at = expires_at;
        Ok(())
    }

    /// Extends the lease.
    pub fn renew(&self, lease_id: Uuid) -> Result<(), Refusal> {
        let (mut state, expires_at) = self.open();
        let lease = state
            .leases
            .get_mut(&lease_id)
            .ok_or(Refusal::LeaseNotActive)?;
        lease.expires_at = expires_at;
        Ok(())
    }

    /// Ends the lease; does nothing if it is not active.
    pub fn release(&self, lease_id: Uuid) {
        self.open().0.end_lease(lease_id);
    }

    /// Starts a message: locks the state, reads the clock and ends every lapsed lease. Also returns
    /// when a lease that this message claims or extends will expire.
    fn open(&self) -> (MutexGuard<'_, State>, Instant) {
        let mut state = self.state.lock().unwrap();
        let now = Instant::now();
        state.end_lapsed_leases(now);
        (state, now + self.lease_ttl)
    }
}

/// A pocket's records by record key, oldest first.
type Pocket = IndexMap<String, Record>;

/// Every pocket is either in the pocket order once, with at least one record, or under one lease.
#[derive(Default)]
struct State {
    pockets: HashMap<String, Pocket>,
    order: VecDeque<String>,
    leases: HashMap<Uuid, Lease>,
}

/// One consumer's exclusive claim on one pocket. A consumer has at most one.
struct Lease {
    consumer_id: String,
    pocket_key: String,
    /// The rank handed out for each unacked record key; all of them are still in the pocket.
    held: HashMap<String, i64>,
    expires_at: Instant,
}

impl State {
    fn lease_and_pocket(&mut self, lease_id: Uuid) -> Option<(&mut Lease, &mut Pocket)> {
        let lease = self.leases.get_mut(&lease_id)?;
        let pocket = self.pockets.get_mut(&lease.pocket_key)?;
        Some((lease, pocket))
    }

    /// The consumer's lease, if its pocket has a record the lease does not hold. Otherwise ends it.
    fn continue_lease(&mut self, consumer_id: &str) -> Option<Uuid> {
        let (&lease_id, lease) = self
            .leases
            .iter()
            .find(|(_, lease)| lease.consumer_id == consumer_id)?;
        if self.pockets[&lease.pocket_key].len() > lease.held.len() {
            return Some(lease_id);
        }
        self.end_lease(lease_id);
        None
    }

    fn claim_front_pocket(&mut self, consumer_id: &str, expires_at: Instant) -> Option<Uuid> {
        let lease = Lease {
            consumer_id: consumer_id.to_owned(),
            pocket_key: self.order.pop_front()?,
            held: HashMap::new(),
            expires_at,
        };
        let lease_id = Uuid::new_v4();
        self.leases.insert(lease_id, lease);
        Some(lease_id)
    }

    /// Ends a lease. Its pocket joins the back of the pocket order, or is forgotten if it is empty.
    fn end_lease(&mut self, lease_id: Uuid) {
        let Some(Lease { pocket_key, .. }) = self.leases.remove(&lease_id) else {
            return;
        };
        if self.pockets[&pocket_key].is_empty() {
            self.pockets.remove(&pocket_key);
        } else {
            self.order.push_back(pocket_key);
        }
    }

    /// Ends every lease that has expired, in the order of expiry and then of pocket key.
    fn end_lapsed_leases(&mut self, now: Instant) {
        let mut lapsed: Vec<_> = self
            .leases
            .iter()
            .filter(|(_, lease)| lease.expires_at <= now)
            .map(|(&lease_id, lease)| (lease.expires_at, lease.pocket_key.clone(), lease_id))
            .collect();
        lapsed.sort();
        for (_, _, lease_id) in lapsed {
            self.end_lease(lease_id);
        }
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use tokio::time;

    use super::Outcome::{Created, Stale, Superseded};
    use super::Refusal::{LeaseNotActive, RecordNotHeld};
    use super::*;

    const TTL: Duration = Duration::from_secs(60);
    const ALMOST_TTL: Duration = Duration::from_secs(59);
    const A_SECOND: Duration = Duration::from_secs(1);

    impl Queue {
        /// Asserts the invariants of the state.
        fn check(&self) {
            let state = self.state.lock().unwrap();
            let leases = || state.leases.values();

            let queued_or_leased: Vec<_> = state
                .order
                .iter()
                .chain(leases().map(|lease| &lease.pocket_key))
                .collect();
            let distinct: HashSet<_> = queued_or_leased.iter().copied().collect();
            assert_eq!(distinct.len(), queued_or_leased.len());
            assert_eq!(distinct, state.pockets.keys().collect());

            assert!(state.order.iter().all(|key| !state.pockets[key].is_empty()));

            let consumers: HashSet<_> = leases().map(|lease| &lease.consumer_id).collect();
            assert_eq!(consumers.len(), state.leases.len());

            for lease in leases() {
                let pocket = &state.pockets[&lease.pocket_key];
                assert!(lease.held.keys().all(|key| pocket.contains_key(key)));
            }
        }
    }

    /// Publishes a record whose payload is its rank.
    fn publish(queue: &Queue, pocket_key: &str, record_key: &str, rank: i64) -> Outcome {
        let record = Record {
            record_key: record_key.to_owned(),
            rank,
            payload: RawValue::from_string(rank.to_string()).unwrap(),
        };
        let outcome = queue.publish(pocket_key.to_owned(), record);
        queue.check();
        outcome
    }

    /// Pulls a batch and writes it as `pocket: key@payload key@payload`.
    fn pull(queue: &Queue, consumer_id: &str, limit: usize) -> Option<(Uuid, String)> {
        let batch = queue.pull(consumer_id, NonZeroUsize::new(limit).unwrap());
        queue.check();
        batch.map(|batch| {
            let mut text = format!("{}:", batch.pocket_key);
            for record in batch.records {
                assert_eq!(record.payload.get(), record.rank.to_string());
                text += &format!(" {}@{}", record.record_key, record.payload);
            }
            (batch.lease_id, text)
        })
    }

    /// Pulls when there must be something to hand out.
    fn pull_some(queue: &Queue, consumer_id: &str, limit: usize) -> (Uuid, String) {
        pull(queue, consumer_id, limit).expect("a batch")
    }

    fn ack(queue: &Queue, lease_id: Uuid, record_key: &str) -> Result<(), Refusal> {
        let reply = queue.ack(lease_id, record_key);
        queue.check();
        reply
    }

    fn renew(queue: &Queue, lease_id: Uuid) -> Result<(), Refusal> {
        let reply = queue.renew(lease_id);
        queue.check();
        reply
    }

    fn release(queue: &Queue, lease_id: Uuid) {
        queue.release(lease_id);
        queue.check();
    }

    #[tokio::test(start_paused = true)]
    async fn a_higher_rank_supersedes_in_place_and_any_other_is_stale() {
        let queue = Queue::new(TTL);
        assert_eq!(publish(&queue, "a", "k1", 5), Created);
        assert_eq!(publish(&queue, "a", "k2", 1), Created);
        assert_eq!(publish(&queue, "a", "k1", 7), Superseded);
        assert_eq!(publish(&queue, "a", "k1", 6), Stale);
        assert_eq!(publish(&queue, "a", "k1", 7), Stale);
        let other_payload = Record {
            record_key: "k1".to_owned(),
            rank: 7,
            payload: RawValue::from_string("null".to_owned()).unwrap(),
        };
        assert_eq!(queue.publish("a".to_owned(), other_payload), Stale);
        queue.check();

        assert_eq!(pull_some(&queue, "w1", 10).1, "a: k1@7 k2@1");
    }

    #[tokio::test(start_paused = true)]
    async fn pockets_are_served_first_in_first_out_to_one_consumer_each() {
        let queue = Queue::new(TTL);
        publish(&queue, "b", "k1", 1);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "b", "k2", 1);

        assert_eq!(pull_some(&queue, "w1", 1).1, "b: k1@1");
        assert_eq!(pull_some(&queue, "w2", 1).1, "a: k1@1");
        assert_eq!(pull(&queue, "w3", 1), None);
    }

    #[tokio::test(start_paused = true)]
    async fn a_pull_continues_in_the_consumers_pocket() {
        let queue = Queue::new(TTL);
        for record_key in ["k1", "k2", "k3", "k4"] {
            publish(&queue, "a", record_key, 1);
        }
        publish(&queue, "b", "k1", 1);

        let (lease, batch) = pull_some(&queue, "w1", 1);
        assert_eq!(batch, "a: k1@1");
        assert_eq!(pull_some(&queue, "w1", 2), (lease, "a: k2@1 k3@1".into()));
        assert_eq!(pull_some(&queue, "w1", 2), (lease, "a: k4@1".into()));
    }

    #[tokio::test(start_paused = true)]
    async fn an_ack_removes_a_held_record() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        let (lease, _) = pull_some(&queue, "w1", 10);

        assert_eq!(ack(&queue, lease, "k1"), Ok(()));
        assert_eq!(ack(&queue, lease, "k1"), Err(RecordNotHeld));
        release(&queue, lease);
        assert_eq!(pull_some(&queue, "w1", 10).1, "a: k2@1");
    }

    #[tokio::test(start_paused = true)]
    async fn a_refused_ack_changes_nothing() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        let (lease, _) = pull_some(&queue, "w1", 1);

        time::advance(A_SECOND).await;
        assert_eq!(ack(&queue, lease, "k2"), Err(RecordNotHeld));
        assert_eq!(ack(&queue, Uuid::new_v4(), "k1"), Err(LeaseNotActive));

        // Neither refusal extended the lease: it lapses one TTL after the pull.
        time::advance(ALMOST_TTL).await;
        assert_eq!(ack(&queue, lease, "k1"), Err(LeaseNotActive));
        assert_eq!(pull_some(&queue, "w1", 10).1, "a: k1@1 k2@1");
    }

    #[tokio::test(start_paused = true)]
    async fn a_version_published_while_the_old_one_is_held_waits_for_its_ack() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        publish(&queue, "a", "k3", 1);
        let (lease, _) = pull_some(&queue, "w1", 1);

        assert_eq!(publish(&queue, "a", "k1", 2), Superseded);
        assert_eq!(pull_some(&queue, "w1", 1), (lease, "a: k2@1".into()));
        assert_eq!(ack(&queue, lease, "k1"), Ok(()));
        assert_eq!(pull_some(&queue, "w1", 10), (lease, "a: k1@2 k3@1".into()));
    }

    #[tokio::test(start_paused = true)]
    async fn a_pull_that_finds_nothing_more_moves_on_to_the_next_pocket() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        publish(&queue, "b", "k1", 1);

        let (a, _) = pull_some(&queue, "w1", 10);
        ack(&queue, a, "k1").unwrap();
        let (b, batch) = pull_some(&queue, "w1", 10);
        assert_eq!(batch, "b: k1@1");
        assert_eq!(renew(&queue, a), Err(LeaseNotActive));

        ack(&queue, b, "k1").unwrap();
        assert_eq!(pull_some(&queue, "w1", 10).1, "a: k2@1");
    }

    #[tokio::test(start_paused = true)]
    async fn a_drained_pocket_is_forgotten() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 5);
        let (lease, _) = pull_some(&queue, "w1", 1);
        ack(&queue, lease, "k1").unwrap();
        assert_eq!(pull(&queue, "w1", 1), None);

        assert_eq!(publish(&queue, "a", "k1", 1), Created);
        assert_eq!(pull_some(&queue, "w1", 1).1, "a: k1@1");
    }

    #[tokio::test(start_paused = true)]
    async fn a_release_ends_the_lease_and_requeues_its_pocket_at_the_back() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "b", "k1", 1);

        let (a, _) = pull_some(&queue, "w1", 1);
        release(&queue, a);
        release(&queue, a);
        assert_eq!(ack(&queue, a, "k1"), Err(LeaseNotActive));
        assert_eq!(renew(&queue, a), Err(LeaseNotActive));

        let (b, batch) = pull_some(&queue, "w1", 1);
        assert_eq!(batch, "b: k1@1");
        ack(&queue, b, "k1").unwrap();
        release(&queue, b);
        assert_eq!(pull_some(&queue, "w1", 1).1, "a: k1@1");
        assert_eq!(pull(&queue, "w2", 1), None);
    }

    #[tokio::test(start_paused = true)]
    async fn an_idle_lease_lapses_and_its_pocket_requeues_at_the_back() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        publish(&queue, "b", "k1", 1);
        let (lease, _) = pull_some(&queue, "w1", 1);

        time::advance(TTL).await;
        assert_eq!(renew(&queue, lease), Err(LeaseNotActive));
        assert_eq!(pull_some(&queue, "w2", 1).1, "b: k1@1");
        assert_eq!(pull_some(&queue, "w3", 1).1, "a: k1@1");

        // A consumer's own lapsed lease is not continued: its pull starts the pocket afresh.
        time::advance(TTL).await;
        assert_eq!(pull_some(&queue, "w3", 10).1, "a: k1@1 k2@1");
    }

    #[tokio::test(start_paused = true)]
    async fn leases_that_lapse_together_requeue_by_expiry_then_pocket_key() {
        let queue = Queue::new(TTL);
        for pocket_key in ["f", "e", "d", "c", "b", "a"] {
            publish(&queue, pocket_key, "k1", 1);
        }
        pull_some(&queue, "w1", 1);
        time::advance(A_SECOND).await;
        for consumer_id in ["w2", "w3", "w4", "w5", "w6"] {
            pull_some(&queue, consumer_id, 1);
        }

        time::advance(TTL).await;
        publish(&queue, "g", "k1", 1);
        for (consumer_id, batch) in [
            ("w1", "f: k1@1"),
            ("w2", "a: k1@1"),
            ("w3", "b: k1@1"),
            ("w4", "c: k1@1"),
            ("w5", "d: k1@1"),
            ("w6", "e: k1@1"),
            ("w7", "g: k1@1"),
        ] {
            assert_eq!(pull_some(&queue, consumer_id, 1).1, batch);
        }
    }

    #[tokio::test(start_paused = true)]
    async fn pull_ack_and_renew_each_extend_the_lease() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        publish(&queue, "a", "k2", 1);
        let (lease, _) = pull_some(&queue, "w1", 1);

        time::advance(ALMOST_TTL).await;
        assert_eq!(pull_some(&queue, "w1", 1), (lease, "a: k2@1".into()));
        time::advance(ALMOST_TTL).await;
        assert_eq!(ack(&queue, lease, "k1"), Ok(()));
        time::advance(ALMOST_TTL).await;
        assert_eq!(renew(&queue, lease), Ok(()));
        time::advance(ALMOST_TTL).await;
        assert_eq!(ack(&queue, lease, "k2"), Ok(()));
    }

    #[tokio::test(start_paused = true)]
    async fn a_publish_into_a_leased_empty_pocket_goes_to_its_holder() {
        let queue = Queue::new(TTL);
        publish(&queue, "a", "k1", 1);
        let (lease, _) = pull_some(&queue, "w1", 1);
        ack(&queue, lease, "k1").unwrap();

        assert_eq!(publish(&queue, "a", "k2", 1), Created);
        assert_eq!(pull(&queue, "w2", 1), None);
        assert_eq!(pull_some(&queue, "w1", 1), (lease, "a: k2@1".into()));
    }

    #[tokio::test(start_paused = true)]
    async fn acking_the_oldest_record_keeps_the_order_of_the_rest() {
        let queue = Queue::new(TTL);
        for record_key in ["k1", "k2", "k3", "k4"] {
            publish(&queue, "a", record_key, 1);
        }
        let (lease, _) = pull_some(&queue, "w1", 1);
        ack(&queue, lease, "k1").unwrap();

        assert_eq!(pull_some(&queue, "w1", 10).1, "a: k2@1 k3@1 k4@1");
    }
}
