//! The queue of `docs/specs/pachinko.allium`: ranked records in pockets, each pocket handed out
//! under one exclusive lease at a time. Rules, invariants and guarantees keep the names they
//! have there.

mod clock;
mod config;
mod pocket;
mod record;
mod refusal;
mod shed;

use std::collections::BTreeMap;
use std::sync::{Arc, Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use serde::Serialize;
use uuid::{ContextV7, Timestamp, Uuid};

use self::clock::Clock;
pub(crate) use self::config::{Config, ConfigRefused};
pub(crate) use self::pocket::Mark;
use self::pocket::{NextPosition, Pocket, Status};
pub(crate) use self::record::{RecordName, Version};
pub(crate) use self::refusal::Refusal;
use self::shed::{Reason, Shed};

/// The deployment's one queue. Every message is applied whole, one at a time, and only `tick`
/// ends a lease or drops a shed entry because time has passed.
#[derive(Debug)]
pub(crate) struct Queue {
    state: Mutex<State>,
}

/// What a publish answers (`Published`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum PublishOutcome {
    Created,
    NewKey,
    Superseded,
    Stale,
}

/// What a pull answers.
#[derive(Debug, PartialEq, Eq)]
pub(crate) enum PullOutcome {
    Batch(Batch),
    NoPocketAvailable,
    NothingClaimed,
}

/// The records one pull handed out, oldest first, and the lease they are held under.
#[derive(Debug, PartialEq, Eq)]
pub(crate) struct Batch {
    pub(crate) lease_id: Uuid,
    pub(crate) pocket_key: String,
    pub(crate) expires_at: u64,
    pub(crate) records: Vec<Arc<Version>>,
}

/// What the `Consuming` surface exposes of a consumer's lease: every record it holds, smallest
/// position first, at the version handed out.
#[derive(Debug, PartialEq, Eq)]
pub(crate) struct LeaseView {
    pub(crate) lease_id: Uuid,
    pub(crate) pocket_key: String,
    pub(crate) expires_at: u64,
    pub(crate) records: Vec<(Arc<Version>, Mark)>,
}

/// What becomes of a released lease's pocket (`Released`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum PocketFate {
    Queued,
    Idle,
}

/// What a tick did (`TickReportsLeasesAndCounts`): the leases it lapsed, in that order, and how
/// many entries it removed from each shed queue.
#[derive(Debug, Default, PartialEq, Eq)]
pub(crate) struct TickReport {
    pub(crate) lapsed: Vec<Uuid>,
    pub(crate) superseded: usize,
    pub(crate) dead_letters: usize,
}

#[derive(Debug)]
struct State {
    config: Config,
    clock: Clock,
    next_position: NextPosition,
    lease_ids: ContextV7,
    pockets: BTreeMap<String, Pocket>,
    /// The pocket order: the key of every queued pocket, by position.
    order: BTreeMap<u64, String>,
    /// The active leases. Ids rise, so they stand in grant order. An ended lease is forgotten.
    leases: BTreeMap<Uuid, Lease>,
    shed: Shed,
}

#[derive(Debug)]
struct Lease {
    consumer_id: String,
    pocket_key: String,
    /// The pocket's place in the pocket order, which a lapse gives back to it.
    pocket_position: u64,
    expires_at: u64,
}

impl Queue {
    /// `StartDeployment`.
    pub(crate) fn start(config: Config) -> Result<Self, ConfigRefused> {
        let config = config.check()?;
        let state = State {
            config,
            clock: Clock::start(),
            next_position: NextPosition::default(),
            lease_ids: ContextV7::new(),
            pockets: BTreeMap::new(),
            order: BTreeMap::new(),
            leases: BTreeMap::new(),
            shed: Shed::new(&config),
        };
        Ok(Self {
            state: Mutex::new(state),
        })
    }

    /// Stores a version of a record, or sheds it when a higher rank is stored already.
    pub(crate) fn publish(
        &self,
        name: RecordName,
        rank: i64,
        payload: Vec<u8>,
    ) -> Result<PublishOutcome, Refusal> {
        self.state().publish(name, rank, payload)
    }

    /// Publishes each row in turn as one message: no other message comes between two rows.
    pub(crate) fn publish_batch(
        &self,
        rows: Vec<(RecordName, i64, Vec<u8>)>,
    ) -> Vec<Result<PublishOutcome, Refusal>> {
        let mut state = self.state();
        let publish = |(name, rank, payload)| state.publish(name, rank, payload);
        rows.into_iter().map(publish).collect()
    }

    /// Hands the consumer up to `limit` more records, from the pocket it leases or else from the
    /// front pocket, which it then leases.
    pub(crate) fn pull(&self, consumer_id: &str, limit: i64) -> PullOutcome {
        let mut state = self.state();
        let batch = match state.lease_of(consumer_id) {
            Some((lease_id, _)) => state.pull_within_lease(lease_id, limit),
            // PullClaimsNothing
            None if limit < 1 => return PullOutcome::NothingClaimed,
            None => state.pull_claims_front_pocket(consumer_id, limit),
        };
        // PullFindsNoPocket
        batch.map_or(PullOutcome::NoPocketAvailable, PullOutcome::Batch)
    }

    /// `AckMarksRecord` and `AckRepeats`. Answers when the lease now expires.
    pub(crate) fn ack(
        &self,
        consumer_id: &str,
        lease_id: Uuid,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<u64, Refusal> {
        self.settle(consumer_id, lease_id, (pocket_key, record_key), |_| {
            Mark::Acked
        })
    }

    /// `NackMarksRecord` and `NackRepeats`. Answers when the lease now expires.
    pub(crate) fn nack(
        &self,
        consumer_id: &str,
        lease_id: Uuid,
        pocket_key: &str,
        record_key: &str,
    ) -> Result<u64, Refusal> {
        let name = (pocket_key, record_key);
        self.settle(consumer_id, lease_id, name, Mark::Nacked)
    }

    /// `Renew`. Answers when the lease now expires.
    pub(crate) fn renew(&self, consumer_id: &str, lease_id: Uuid) -> Result<u64, Refusal> {
        let mut state = self.state();
        let at = state.clock.at();
        let expires_at = state.expiry(at);
        let (lease, _) = state.leased(consumer_id, lease_id)?;
        lease.expires_at = expires_at;
        state.clock.set_latest(at);
        Ok(expires_at)
    }

    /// `ReleaseRequeuesPocket` and `ReleaseIdlesEmptyPocket`.
    pub(crate) fn release(&self, consumer_id: &str, lease_id: Uuid) -> Result<PocketFate, Refusal> {
        let mut state = self.state();
        state.leased(consumer_id, lease_id)?;
        let at = state.clock.at();
        let (lease, pocket) = state
            .end_lease(lease_id, at)
            .ok_or(Refusal::LeaseNotActive(lease_id))?;
        pocket.consecutive_expiries = 0;
        let fate = if pocket.is_empty() {
            pocket.status = Status::Idle;
            PocketFate::Idle
        } else {
            state.queue_at_back(&lease.pocket_key);
            PocketFate::Queued
        };
        state.clock.set_latest(at);
        Ok(fate)
    }

    /// The lease read of the `Consuming` surface.
    pub(crate) fn lease(&self, consumer_id: &str) -> Option<LeaseView> {
        let state = self.state();
        let (lease_id, lease) = state.lease_of(consumer_id)?;
        let pocket = state.pockets.get(&lease.pocket_key)?;
        Some(LeaseView {
            lease_id,
            pocket_key: lease.pocket_key.clone(),
            expires_at: lease.expires_at,
            records: pocket
                .held
                .values()
                .map(|held| (Arc::clone(&held.version), held.mark))
                .collect(),
        })
    }

    /// `Tick`: at one time, lapses every lease due and then decays every shed entry due
    /// (`TickDrains`, `TickAppliesInOrder`).
    pub(crate) fn tick(&self) -> TickReport {
        let mut state = self.state();
        let at = state.clock.at();
        // TickMovesTimeOn
        state.clock.set_latest(at);
        let lapsed = state.due_leases(at);
        for lease_id in &lapsed {
            state.lapse(*lease_id, at);
        }
        TickReport {
            lapsed,
            superseded: state.shed.decay_superseded(at),
            dead_letters: state.shed.decay_dead_letters(at),
        }
    }

    /// Marks a held record and extends the lease. `mark` is given the time of the action.
    fn settle(
        &self,
        consumer_id: &str,
        lease_id: Uuid,
        (pocket_key, record_key): (&str, &str),
        mark: fn(u64) -> Mark,
    ) -> Result<u64, Refusal> {
        let mut state = self.state();
        let at = state.clock.at();
        let expires_at = state.expiry(at);
        let (lease, pocket) = state.leased(consumer_id, lease_id)?;
        let held = if lease.pocket_key == pocket_key {
            pocket.held_record(record_key)
        } else {
            None
        };
        let held = held.ok_or_else(|| Refusal::RecordNotHeld {
            pocket_key: pocket_key.to_owned(),
            record_key: record_key.to_owned(),
        })?;
        if !held.mark(mark(at)) {
            return Err(Refusal::MarkConflict {
                pocket_key: pocket_key.to_owned(),
                record_key: record_key.to_owned(),
            });
        }
        pocket.consecutive_expiries = 0;
        lease.expires_at = expires_at;
        state.clock.set_latest(at);
        Ok(expires_at)
    }

    /// A panic aborts the process in every build but the tests' (Cargo.toml), so a poisoned lock
    /// is never met in service.
    fn state(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }
}

impl State {
    fn publish(
        &mut self,
        name: RecordName,
        rank: i64,
        payload: Vec<u8>,
    ) -> Result<PublishOutcome, Refusal> {
        let RecordName {
            pocket_key,
            record_key,
        } = name;
        let stored_rank = self
            .pockets
            .get(&pocket_key)
            .map(|pocket| pocket.stored_rank(&record_key));
        if stored_rank == Some(Some(rank)) {
            return Err(Refusal::EqualRank {
                pocket_key,
                record_key,
                rank,
            });
        }
        let version = Arc::new(Version {
            record_key,
            rank,
            payload,
        });
        Ok(match stored_rank {
            None => self.publish_into_new_pocket(pocket_key, version),
            Some(None) => self.publish_new_key(&pocket_key, version),
            Some(Some(stored)) if stored < rank => self.supersede(&pocket_key, version),
            Some(Some(_)) => self.drop_stale_publish(&pocket_key, version),
        })
    }

    fn publish_into_new_pocket(
        &mut self,
        pocket_key: String,
        version: Arc<Version>,
    ) -> PublishOutcome {
        let mut pocket = Pocket::new();
        self.order
            .insert(self.next_position.take(), pocket_key.clone());
        pocket.queue(self.next_position.take(), version);
        self.pockets.insert(pocket_key, pocket);
        PublishOutcome::Created
    }

    fn publish_new_key(&mut self, pocket_key: &str, version: Arc<Version>) -> PublishOutcome {
        let position = self.next_position.take();
        if let Some(pocket) = self.pockets.get_mut(pocket_key) {
            pocket.queue(position, version);
        }
        self.touch_pocket(pocket_key);
        PublishOutcome::NewKey
    }

    /// `Supersede`, or `DeferBehindHeldVersion` when the loser is a version a consumer holds.
    fn supersede(&mut self, pocket_key: &str, version: Arc<Version>) -> PublishOutcome {
        let loser = self
            .pockets
            .get_mut(pocket_key)
            .and_then(|pocket| pocket.supersede(version, &mut self.next_position));
        if let Some(loser) = loser {
            self.shed_now(pocket_key, loser, Reason::Superseded);
        }
        self.touch_pocket(pocket_key);
        PublishOutcome::Superseded
    }

    fn drop_stale_publish(&mut self, pocket_key: &str, version: Arc<Version>) -> PublishOutcome {
        self.shed_now(pocket_key, version, Reason::Stale);
        PublishOutcome::Stale
    }

    fn shed_now(&mut self, pocket_key: &str, version: Arc<Version>, reason: Reason) {
        let at = self.clock.at();
        self.shed.supersede(pocket_key, version, reason, at);
        self.clock.set_latest(at);
    }

    /// `PocketTouched`, answered by `ReviveIdlePocket` and `ReviveParkedPocket`.
    fn touch_pocket(&mut self, pocket_key: &str) {
        if let Some(pocket) = self.pockets.get_mut(pocket_key)
            && matches!(pocket.status, Status::Idle | Status::Parked)
        {
            pocket.consecutive_expiries = 0;
            self.queue_at_back(pocket_key);
        }
    }

    /// Queues a pocket at a fresh position.
    fn queue_at_back(&mut self, pocket_key: &str) {
        let position = self.next_position.take();
        self.queue_at(position, pocket_key);
    }

    fn queue_at(&mut self, position: u64, pocket_key: &str) {
        if let Some(pocket) = self.pockets.get_mut(pocket_key) {
            pocket.status = Status::Queued;
            self.order.insert(position, pocket_key.to_owned());
        }
    }

    fn pull_within_lease(&mut self, lease_id: Uuid, limit: i64) -> Option<Batch> {
        let at = self.clock.at();
        let expires_at = self.expiry(at);
        self.clock.set_latest(at);
        self.leases.get_mut(&lease_id)?.expires_at = expires_at;
        self.hand_out(lease_id, limit)
    }

    fn pull_claims_front_pocket(&mut self, consumer_id: &str, limit: i64) -> Option<Batch> {
        let (pocket_position, pocket_key) = self.order.pop_first()?;
        let at = self.clock.at();
        let expires_at = self.expiry(at);
        self.clock.set_latest(at);
        let lease_id = self.new_lease_id(at);
        self.pockets.get_mut(&pocket_key)?.status = Status::Leased;
        let lease = Lease {
            consumer_id: consumer_id.to_owned(),
            pocket_key,
            pocket_position,
            expires_at,
        };
        self.leases.insert(lease_id, lease);
        self.hand_out(lease_id, limit)
    }

    /// The batch of a pull under a lease (`OldestFirst`).
    fn hand_out(&mut self, lease_id: Uuid, limit: i64) -> Option<Batch> {
        let count = limit.min(self.config.max_pull_batch);
        let lease = self.leases.get(&lease_id)?;
        let pocket = self.pockets.get_mut(&lease.pocket_key)?;
        Some(Batch {
            lease_id,
            pocket_key: lease.pocket_key.clone(),
            expires_at: lease.expires_at,
            // A negative count hands out nothing, as zero does.
            records: pocket.hold_oldest(usize::try_from(count).unwrap_or(0)),
        })
    }

    /// A version 7 UUID stamped `at` and above every one before it: the context counts up within
    /// a millisecond and moves to the next one if its count ever runs out.
    fn new_lease_id(&self, at: u64) -> Uuid {
        let at = Duration::from_millis(at);
        Uuid::new_v7(Timestamp::from_unix(
            &self.lease_ids,
            at.as_secs(),
            at.subsec_nanos(),
        ))
    }

    const fn expiry(&self, at: u64) -> u64 {
        at.saturating_add_signed(self.config.lease_ttl_ms)
    }

    /// The consumer's active lease, if it has one.
    fn lease_of(&self, consumer_id: &str) -> Option<(Uuid, &Lease)> {
        self.leases
            .iter()
            .find(|(_, lease)| lease.consumer_id == consumer_id)
            .map(|(lease_id, lease)| (*lease_id, lease))
    }

    /// The lease an action names, once it is found active and the consumer's, and its pocket.
    fn leased(
        &mut self,
        consumer_id: &str,
        lease_id: Uuid,
    ) -> Result<(&mut Lease, &mut Pocket), Refusal> {
        let not_active = Refusal::LeaseNotActive(lease_id);
        let Some(lease) = self.leases.get_mut(&lease_id) else {
            return Err(not_active);
        };
        if lease.consumer_id != consumer_id {
            return Err(Refusal::LeaseNotYours(lease_id));
        }
        let pocket = self.pockets.get_mut(&lease.pocket_key).ok_or(not_active)?;
        Ok((lease, pocket))
    }

    /// The leases due at `at`: earliest `expires_at` first, and then in grant order.
    fn due_leases(&self, at: u64) -> Vec<Uuid> {
        let mut due: Vec<_> = self
            .leases
            .iter()
            .filter(|(_, lease)| lease.expires_at <= at)
            .collect();
        // The sort is stable, and the leases stand in grant order.
        due.sort_by_key(|(_, lease)| lease.expires_at);
        due.into_iter().map(|(lease_id, _)| *lease_id).collect()
    }

    /// `LeaseLapses`, with the expiry rule that answers it.
    fn lapse(&mut self, lease_id: Uuid, at: u64) {
        let max_consecutive_expiries = self.config.max_consecutive_expiries;
        let Some((lease, pocket)) = self.end_lease(lease_id, at) else {
            return;
        };
        pocket.consecutive_expiries += 1;
        if pocket.consecutive_expiries >= max_consecutive_expiries {
            // LeaseExpiryParksPocket
            pocket.status = Status::Parked;
        } else if pocket.is_empty() {
            // LeaseExpiryIdlesEmptyPocket
            pocket.status = Status::Idle;
        } else {
            // LeaseExpiryKeepsPocketAtFront
            self.queue_at(lease.pocket_position, &lease.pocket_key);
        }
    }

    /// Ends a lease and reconciles its held set. The caller says where the pocket goes.
    fn end_lease(&mut self, lease_id: Uuid, ended_at: u64) -> Option<(Lease, &mut Pocket)> {
        let lease = self.leases.remove(&lease_id)?;
        let pocket = self.pockets.get_mut(&lease.pocket_key)?;
        pocket.end_lease(&lease, ended_at, &mut self.shed);
        Some((lease, pocket))
    }
}

#[cfg(test)]
mod tests;
