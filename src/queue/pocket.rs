//! One pocket: its records, queued or held, and what a lease's end makes of the held ones.

use std::collections::BTreeMap;
use std::mem;
use std::sync::Arc;

use serde::Serialize;

use super::Lease;
use super::record::Version;
use super::shed::{Reason, Shed};

/// The specification's `queue.next_position`. Each position is given once, and later ones are
/// larger.
#[derive(Debug, Default)]
pub(super) struct NextPosition(pub(super) u64);

impl NextPosition {
    pub(super) const fn take(&mut self) -> u64 {
        let position = self.0;
        self.0 += 1;
        position
    }
}

/// A pocket's states. Its position is kept where it is used: in the pocket order while it is
/// queued and in its lease while it is leased.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Status {
    Queued,
    Leased,
    Idle,
    Parked,
}

/// What the consumer has said of a held record.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub(crate) enum Mark {
    Unsettled,
    Acked,
    /// Carries the time the nack was processed.
    Nacked(#[serde(skip)] u64),
}

/// A record handed out under the pocket's lease, at the version it was handed out with.
#[derive(Debug)]
pub(super) struct Held {
    pub(super) version: Arc<Version>,
    pub(super) mark: Mark,
    pub(super) deferred: Option<Deferred>,
}

/// A newer version waiting behind a held one, and its arrival position.
#[derive(Debug)]
pub(super) struct Deferred {
    pub(super) position: u64,
    pub(super) version: Arc<Version>,
}

/// A record is in `queued` or in `held`, under its position, and `positions` finds it by key.
#[derive(Debug)]
pub(super) struct Pocket {
    pub(super) status: Status,
    pub(super) consecutive_expiries: i64,
    pub(super) positions: BTreeMap<String, u64>,
    pub(super) queued: BTreeMap<u64, Arc<Version>>,
    pub(super) held: BTreeMap<u64, Held>,
}

impl Pocket {
    pub(super) const fn new() -> Self {
        Self {
            status: Status::Queued,
            consecutive_expiries: 0,
            positions: BTreeMap::new(),
            queued: BTreeMap::new(),
            held: BTreeMap::new(),
        }
    }

    pub(super) fn is_empty(&self) -> bool {
        self.positions.is_empty()
    }

    /// The rank of the key's newest version, which a deferred one is when there is one.
    pub(super) fn stored_rank(&self, record_key: &str) -> Option<i64> {
        let position = self.positions.get(record_key)?;
        let queued = self.queued.get(position);
        let newest = queued.or_else(|| self.held.get(position).map(Held::newest))?;
        Some(newest.rank)
    }

    /// Queues a version at a position, in place of any its key had.
    pub(super) fn queue(&mut self, position: u64, version: Arc<Version>) {
        self.positions.insert(version.record_key.clone(), position);
        self.queued.insert(position, version);
    }

    /// Stores a version of higher rank and returns the loser when it is shed at once
    /// (`Supersede`). A held version is not: the new one waits behind it
    /// (`DeferBehindHeldVersion`).
    pub(super) fn supersede(
        &mut self,
        version: Arc<Version>,
        next_position: &mut NextPosition,
    ) -> Option<Arc<Version>> {
        let position = self.positions.get(&version.record_key)?;
        if let Some(stored) = self.queued.get_mut(position) {
            return Some(mem::replace(stored, version));
        }
        let held = self.held.get_mut(position)?;
        if let Some(deferred) = &mut held.deferred {
            return Some(mem::replace(&mut deferred.version, version));
        }
        held.deferred = Some(Deferred {
            position: next_position.take(),
            version,
        });
        None
    }

    /// `HoldRecord`, for the oldest queued records: moves up to `count` of them to the held set
    /// and returns them, smallest position first.
    pub(super) fn hold_oldest(&mut self, count: usize) -> Vec<Arc<Version>> {
        let mut batch = Vec::new();
        while batch.len() < count
            && let Some((position, version)) = self.queued.pop_first()
        {
            batch.push(Arc::clone(&version));
            let held = Held {
                version,
                mark: Mark::Unsettled,
                deferred: None,
            };
            self.held.insert(position, held);
        }
        batch
    }

    /// The held record of a key, if there is one.
    pub(super) fn held_record(&mut self, record_key: &str) -> Option<&mut Held> {
        self.held.get_mut(self.positions.get(record_key)?)
    }

    /// Reconciles the held set when the lease ends, smallest position first: the table under
    /// "Lease end" in the specification, one arm per rule.
    pub(super) fn end_lease(&mut self, lease: &Lease, ended_at: u64, shed: &mut Shed) {
        for (position, held) in mem::take(&mut self.held) {
            let Held { version, .. } = held;
            match (held.mark, held.deferred) {
                // RequeueUnsettledRecord
                (Mark::Unsettled, None) => self.queue(position, version),
                // SupersedeUnsettledHeldVersion
                (Mark::Unsettled, Some(newer)) => {
                    shed.supersede(&lease.pocket_key, version, Reason::Superseded, ended_at);
                    self.queue(position, newer.version);
                }
                // ConsumeAckedRecord
                (Mark::Acked, None) => {
                    self.positions.remove(&version.record_key);
                }
                // ConsumeAckedVersionQueueDeferred
                (Mark::Acked, Some(newer)) => self.queue(newer.position, newer.version),
                // DeadLetterNackedRecord
                (Mark::Nacked(nacked_at), None) => {
                    self.positions.remove(&version.record_key);
                    shed.dead_letter(lease, version, nacked_at, ended_at);
                }
                // DeadLetterNackedVersionQueueDeferred
                (Mark::Nacked(nacked_at), Some(newer)) => {
                    shed.dead_letter(lease, version, nacked_at, ended_at);
                    self.queue(newer.position, newer.version);
                }
            }
        }
    }
}

impl Held {
    fn newest(&self) -> &Arc<Version> {
        self.deferred
            .as_ref()
            .map_or(&self.version, |deferred| &deferred.version)
    }

    /// Marks the version handed out. The first mark stands: a repeat changes nothing, and the
    /// other mark is refused by answering `false`.
    pub(super) fn mark(&mut self, mark: Mark) -> bool {
        if self.mark == Mark::Unsettled {
            self.mark = mark;
        }
        mem::discriminant(&self.mark) == mem::discriminant(&mark)
    }
}
