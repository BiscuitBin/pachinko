//! The record queue and the records it stores.

use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::iter;
use std::mem;
use std::sync::Arc;

use crate::answer::{
    HeldView, Mark, PublishOutcome, PublishResult, PullOutcome, Refusal, ShedReason, ShedVersion,
};
use crate::held_set::HeldSet;
use crate::rank_memory::{LentRanks, RankMemory, RankMemoryKind};

/// One pocket's records, at most one for each key.
///
/// `P` is the payload and `N` the note given with a nack. The queue reads neither.
///
/// ```
/// use record_queue::RecordQueue;
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// assert_eq!(queue.len(), 1);
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Debug)]
pub struct RecordQueue<P, N = ()> {
    records: BTreeMap<String, Record<P, N>>,
    rank_memory: Box<dyn RankMemory>,
    /// Marks this queue's held sets as its own.
    token: Arc<()>,
    /// The generation of the open held set, or of the next one.
    generation: u64,
    /// Whether a held set is open. One is exactly while a record is held.
    open: bool,
}

#[derive(Clone, Debug)]
struct Record<P, N> {
    /// The version a pull hands out, or has handed out.
    version: Version<P>,
    position: i64,
    state: State<P, N>,
}

#[derive(Clone, Debug)]
struct Version<P> {
    rank: i64,
    payload: P,
}

#[derive(Clone, Debug)]
enum State<P, N> {
    Queued,
    Held {
        mark: Mark,
        /// The note of the first nack. Only a nacked record has one.
        nack_note: Option<N>,
        deferred: Option<Deferred<P>>,
    },
}

/// A newer version that waits behind the held one.
#[derive(Clone, Debug)]
struct Deferred<P> {
    version: Version<P>,
    /// The arrival of the first version deferred in this hold.
    position: i64,
}

impl<P, N> Record<P, N> {
    const fn is_queued(&self) -> bool {
        matches!(self.state, State::Queued)
    }

    const fn deferred(&self) -> Option<&Deferred<P>> {
        match &self.state {
            State::Held { deferred, .. } => deferred.as_ref(),
            State::Queued => None,
        }
    }

    fn newest_rank(&self) -> i64 {
        self.deferred()
            .map_or(self.version.rank, |deferred| deferred.version.rank)
    }

    /// Stores a version newer than every stored one, and returns the version it replaces.
    fn supersede(&mut self, version: Version<P>, arrival: i64) -> Option<Version<P>> {
        let replaced = match &mut self.state {
            State::Queued => &mut self.version,
            State::Held {
                deferred: Some(deferred),
                ..
            } => &mut deferred.version,
            State::Held { deferred, .. } => {
                *deferred = Some(Deferred {
                    version,
                    position: arrival,
                });
                return None;
            }
        };
        Some(mem::replace(replaced, version))
    }
}

// Not derived: a derive would share the token, so each queue would take the other's held set.
impl<P: Clone, N: Clone> Clone for RecordQueue<P, N> {
    fn clone(&self) -> Self {
        Self {
            records: self.records.clone(),
            rank_memory: self.rank_memory.boxed_clone(),
            token: Arc::new(()),
            generation: self.generation,
            open: self.open,
        }
    }
}

// Not derived: a derive would ask for `P: Default` and `N: Default`.
impl<P, N> Default for RecordQueue<P, N> {
    fn default() -> Self {
        Self::new()
    }
}

impl<P, N> RecordQueue<P, N> {
    /// Creates an empty queue that remembers the rank of every key that leaves it.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let queue: RecordQueue<&str> = RecordQueue::new();
    /// assert!(queue.is_empty());
    /// ```
    #[must_use]
    pub fn new() -> Self {
        Self::with_rank_memory(RankMemoryKind::EveryKey)
    }

    /// Creates an empty queue with the rank memory that `kind` names.
    ///
    /// ```
    /// use record_queue::{RankMemoryKind, RecordQueue};
    ///
    /// let queue: RecordQueue<&str> = RecordQueue::with_rank_memory(RankMemoryKind::EveryKey);
    /// assert!(queue.is_empty());
    /// ```
    #[must_use]
    pub fn with_rank_memory(kind: RankMemoryKind) -> Self {
        Self::with_memory(kind.create())
    }

    /// Creates an empty queue that stores a memory made by its caller.
    #[must_use]
    pub fn with_memory(rank_memory: Box<dyn RankMemory>) -> Self {
        Self {
            records: BTreeMap::new(),
            rank_memory,
            token: Arc::new(()),
            generation: 0,
            open: false,
        }
    }

    /// Publishes a version of `key`.
    ///
    /// The version replaces the stored one only if its rank is higher. If the stored one is held,
    /// it stays held and the new version waits behind it. Later ranks are compared with the waiting
    /// version, which a higher rank replaces. A key that has left the queue comes back only at a rank
    /// above the remembered one, which is the rank it last left at.
    ///
    /// `arrival` places a new key among the others, smallest first. Any value is accepted, and it
    /// is used only when `key` has no record or the version is the first to wait behind a held one.
    ///
    /// # Errors
    ///
    /// [`Refusal::EqualRank`] if `rank` equals the newest stored rank of `key` or, when `key` has no
    /// record, its remembered rank.
    ///
    /// ```
    /// use record_queue::{PublishOutcome, RecordQueue, Refusal};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// let higher = queue.publish("k1".to_owned(), 3, 1, "v3")?;
    /// assert_eq!(higher.outcome, PublishOutcome::Superseded);
    /// let lower = queue.publish("k1".to_owned(), 2, 2, "v2")?;
    /// assert_eq!(lower.outcome, PublishOutcome::Stale);
    /// # Ok::<(), Refusal>(())
    /// ```
    pub fn publish(
        &mut self,
        key: String,
        rank: i64,
        arrival: i64,
        payload: P,
    ) -> Result<PublishResult<P, N>, Refusal> {
        let last_rank = |key: &str| self.rank_memory.last_rank(key);
        Self::publish_into(&mut self.records, last_rank, key, rank, arrival, payload)
    }

    /// As `publish`, judging a key that left by `ranks` and not by the queue's own memory.
    pub fn publish_with(
        &mut self,
        ranks: &impl LentRanks,
        key: String,
        rank: i64,
        arrival: i64,
        payload: P,
    ) -> Result<PublishResult<P, N>, Refusal> {
        let last_rank = |key: &str| ranks.last_rank(key);
        Self::publish_into(&mut self.records, last_rank, key, rank, arrival, payload)
    }

    fn publish_into(
        records: &mut BTreeMap<String, Record<P, N>>,
        last_rank: impl FnOnce(&str) -> Option<i64>,
        key: String,
        rank: i64,
        arrival: i64,
        payload: P,
    ) -> Result<PublishResult<P, N>, Refusal> {
        let version = Version { rank, payload };
        let record = records.get_mut(&key);
        let newest = match &record {
            Some(record) => Some(record.newest_rank()),
            None => last_rank(&key),
        };
        let (outcome, reason, shed) = match (newest.map(|newest| rank.cmp(&newest)), record) {
            (Some(Ordering::Equal), _) => return Err(Refusal::EqualRank),
            (Some(Ordering::Less), _) => (PublishOutcome::Stale, ShedReason::Stale, Some(version)),
            (_, Some(record)) => (
                PublishOutcome::Superseded,
                ShedReason::Superseded,
                record.supersede(version, arrival),
            ),
            (_, None) => {
                records.insert(
                    key,
                    Record {
                        version,
                        position: arrival,
                        state: State::Queued,
                    },
                );
                return Ok(PublishResult {
                    outcome: PublishOutcome::NewKey,
                    shed: None,
                });
            }
        };
        let shed = shed.map(|version| ShedVersion {
            key,
            rank: version.rank,
            payload: version.payload,
            reason,
            note: None,
        });
        Ok(PublishResult { outcome, shed })
    }

    /// Holds queued records, smallest position first and then by key, and opens a held set for them.
    ///
    /// Takes up to `limit` records, or all of them if it is `None`. If that is no record, no held
    /// set is opened.
    ///
    /// # Errors
    ///
    /// [`Refusal::AlreadyHeld`] if a held set is open, whatever `limit` is.
    ///
    /// ```
    /// use record_queue::{PullOutcome, RecordQueue};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.publish("k2".to_owned(), 1, 1, "v2")?;
    /// let PullOutcome::Held { records, .. } = queue.pull(Some(1))? else {
    ///     panic!("a record is queued");
    /// };
    /// assert_eq!(records.len(), 1);
    /// assert_eq!(records[0].key, "k1");
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    pub fn pull(&mut self, limit: Option<i64>) -> Result<PullOutcome<P>, Refusal>
    where
        P: Clone,
    {
        if self.open {
            return Err(Refusal::AlreadyHeld);
        }
        let records = self.hold(limit);
        if records.is_empty() {
            return Ok(PullOutcome::NothingHeld);
        }
        self.open = true;
        let held_set = HeldSet::new(&self.token, self.generation);
        Ok(PullOutcome::Held { held_set, records })
    }

    /// Holds more queued records in an open held set, smallest position first and then by key.
    ///
    /// Takes up to `limit` records, or all of them if it is `None`. Returns only those, which is
    /// none if nothing is queued or `limit` is below 1. The held set stays open either way.
    ///
    /// # Errors
    ///
    /// [`Refusal::WrongQueue`] if another queue opened the held set, or else
    /// [`Refusal::HeldSetEnded`] if it has ended.
    ///
    /// ```
    /// use record_queue::{PullOutcome, RecordQueue, Refusal};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.publish("k2".to_owned(), 1, 1, "v2")?;
    /// let PullOutcome::Held { held_set, .. } = queue.pull(Some(1))? else {
    ///     panic!("a record is queued");
    /// };
    /// let more = queue.pull_more(&held_set, None)?;
    /// assert_eq!(more.len(), 1);
    /// assert_eq!(more[0].key, "k2");
    /// assert_eq!(queue.held_records().len(), 2);
    /// # Ok::<(), Refusal>(())
    /// ```
    pub fn pull_more(
        &mut self,
        held_set: &HeldSet,
        limit: Option<i64>,
    ) -> Result<Vec<HeldView<P>>, Refusal>
    where
        P: Clone,
    {
        self.check_open(held_set)?;
        Ok(self.hold(limit))
    }

    /// Holds up to `limit` queued records, or all of them, and returns their views in order.
    fn hold(&mut self, limit: Option<i64>) -> Vec<HeldView<P>>
    where
        P: Clone,
    {
        // On a target with a narrower `usize`, a limit that does not fit is more than can be stored.
        let limit = limit.map_or(usize::MAX, |limit| {
            usize::try_from(limit.max(0)).unwrap_or(usize::MAX)
        });
        let mut queued: Vec<_> = self
            .records
            .iter_mut()
            .filter(|(_, record)| record.is_queued())
            .collect();
        // Selecting a small batch first is cheaper than sorting every queued record.
        if limit < queued.len() {
            queued.select_nth_unstable_by_key(limit, |(key, record)| (record.position, *key));
            queued.truncate(limit);
        }
        queued.sort_by_key(|(key, record)| (record.position, *key));
        // Every view is made before a record changes, because cloning a payload can panic.
        let views = queued
            .iter()
            .map(|(key, record)| held_view(key, record))
            .collect();
        for (_, record) in queued {
            record.state = State::Held {
                mark: Mark::Unsettled,
                nack_note: None,
                deferred: None,
            };
        }
        views
    }

    /// Refuses a held set of another queue, or else one that has ended.
    fn check_open(&self, held_set: &HeldSet) -> Result<(), Refusal> {
        if !held_set.belongs_to(&self.token) {
            return Err(Refusal::WrongQueue);
        }
        if self.open_held_set().as_ref() != Some(held_set) {
            return Err(Refusal::HeldSetEnded);
        }
        Ok(())
    }

    /// Acks a held record, so that the held version is consumed when the held set ends.
    ///
    /// The record stays held until then. Acking it again changes nothing.
    ///
    /// # Errors
    ///
    /// [`Refusal::WrongQueue`] if another queue opened the held set, or else
    /// [`Refusal::HeldSetEnded`] if it has ended. Then [`Refusal::RecordNotHeld`] if the set does
    /// not hold `key`, and [`Refusal::MarkConflict`] if the record is nacked.
    ///
    /// ```
    /// use record_queue::{Mark, RecordQueue};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.pull(None)?;
    /// let held_set = queue.open_held_set().expect("the pull held k1");
    /// queue.ack(&held_set, "k1")?;
    /// assert_eq!(queue.held_records()[0].mark, Mark::Acked);
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    pub fn ack(&mut self, held_set: &HeldSet, key: &str) -> Result<(), Refusal> {
        self.mark(held_set, key, Mark::Acked, None)
    }

    /// Nacks a held record, so that the held version is shed when the held set ends.
    ///
    /// The record stays held until then. The shed version carries `note`. Nacking the record again
    /// changes nothing: the first note stands, even if it was `None`.
    ///
    /// # Errors
    ///
    /// [`Refusal::WrongQueue`] if another queue opened the held set, or else
    /// [`Refusal::HeldSetEnded`] if it has ended. Then [`Refusal::RecordNotHeld`] if the set does
    /// not hold `key`, and [`Refusal::MarkConflict`] if the record is acked.
    ///
    /// ```
    /// use record_queue::{Mark, RecordQueue, Refusal};
    ///
    /// let mut queue: RecordQueue<&str, &str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.pull(None)?;
    /// let held_set = queue.open_held_set().expect("the pull held k1");
    /// queue.nack(&held_set, "k1", Some("bad"))?;
    /// assert_eq!(queue.held_records()[0].mark, Mark::Nacked);
    /// assert_eq!(queue.ack(&held_set, "k1"), Err(Refusal::MarkConflict));
    /// # Ok::<(), Refusal>(())
    /// ```
    pub fn nack(&mut self, held_set: &HeldSet, key: &str, note: Option<N>) -> Result<(), Refusal> {
        self.mark(held_set, key, Mark::Nacked, note)
    }

    /// Marks a held record. The first mark stands, with its note.
    fn mark(
        &mut self,
        held_set: &HeldSet,
        key: &str,
        new: Mark,
        note: Option<N>,
    ) -> Result<(), Refusal> {
        self.check_open(held_set)?;
        let state = self.records.get_mut(key).map(|record| &mut record.state);
        let Some(State::Held {
            mark, nack_note, ..
        }) = state
        else {
            return Err(Refusal::RecordNotHeld);
        };
        if *mark == Mark::Unsettled {
            (*mark, *nack_note) = (new, note);
        } else if *mark != new {
            return Err(Refusal::MarkConflict);
        }
        Ok(())
    }

    /// Ends a held set, and returns the versions this sheds, smallest position first and then by key.
    ///
    /// The mark of each held version, and whether a newer version waits behind it, decide what
    /// becomes of it:
    ///
    /// | Mark | Held version | Newer version, if any |
    /// | --- | --- | --- |
    /// | [`Unsettled`](Mark::Unsettled) | queued again, or shed if there is a newer one | queued at the old position |
    /// | [`Acked`](Mark::Acked) | consumed | queued at the arrival of the first one that waited |
    /// | [`Nacked`](Mark::Nacked) | shed, with its note | queued at the arrival of the first one that waited |
    ///
    /// A key with nothing queued has no record any more. The queue remembers the rank of the version
    /// that left, to judge later ones by, but keeps no copy of a shed version.
    ///
    /// # Errors
    ///
    /// [`Refusal::WrongQueue`] if another queue opened the held set, or else
    /// [`Refusal::HeldSetEnded`] if it has ended.
    ///
    /// # Panics
    ///
    /// Panics if dropping the payload of an acked version panics. The list of shed versions is then
    /// lost, but the held set has ended, and each version that stays is queued as the table says.
    ///
    /// ```
    /// use record_queue::{RecordQueue, Refusal, ShedReason};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.publish("k2".to_owned(), 1, 1, "v2")?;
    /// queue.pull(None)?;
    /// let held_set = queue.open_held_set().expect("the pull held both");
    /// queue.ack(&held_set, "k1")?;
    /// queue.nack(&held_set, "k2", None)?;
    /// let shed = queue.end(&held_set)?;
    /// assert_eq!(shed.len(), 1);
    /// assert_eq!((shed[0].payload, shed[0].reason), ("v2", ShedReason::Nacked));
    /// assert!(queue.is_empty());
    /// assert_eq!(queue.end(&held_set), Err(Refusal::HeldSetEnded));
    /// # Ok::<(), Refusal>(())
    /// ```
    pub fn end(&mut self, held_set: &HeldSet) -> Result<Vec<ShedVersion<P, N>>, Refusal> {
        let (shed, left) = self.end_and_report(held_set)?;
        for (key, rank) in left {
            self.rank_memory.remember(&key, rank);
        }
        Ok(shed)
    }

    /// As `end`, remembering in `ranks` and not in the queue's own memory.
    pub fn end_with(
        &mut self,
        ranks: &mut impl LentRanks,
        held_set: &HeldSet,
    ) -> Result<Vec<ShedVersion<P, N>>, Refusal> {
        let (shed, left) = self.end_and_report(held_set)?;
        for (key, rank) in left {
            ranks.remember(&key, rank);
        }
        Ok(shed)
    }

    /// Ends the set, and also returns each key that left, with its rank.
    #[expect(clippy::type_complexity, reason = "a prototype")]
    fn end_and_report(
        &mut self,
        held_set: &HeldSet,
    ) -> Result<(Vec<ShedVersion<P, N>>, Vec<(String, i64)>), Refusal> {
        self.check_open(held_set)?;
        let mut left = Vec::new();
        self.open = false;
        self.generation += 1;
        let mut shed = Vec::new();
        // Dropped only after every record is back, because dropping a payload can panic.
        let mut consumed = Vec::new();
        for (key, record) in self.take_changed() {
            let State::Held {
                mark,
                nack_note,
                deferred,
            } = record.state
            else {
                continue;
            };
            // Why the held version is shed, if it is, and the position that a newer one takes over. An
            // unsettled version is here only because a newer one waits.
            let (reason, place) = match mark {
                Mark::Unsettled => (Some(ShedReason::Superseded), Some(record.position)),
                Mark::Acked => (None, None),
                Mark::Nacked => (Some(ShedReason::Nacked), None),
            };
            if let Some(newer) = deferred {
                let newer = Record {
                    version: newer.version,
                    position: place.unwrap_or(newer.position),
                    state: State::Queued,
                };
                self.records.insert(key.clone(), newer);
            } else {
                left.push((key.clone(), record.version.rank));
            }
            let version = record.version;
            if let Some(reason) = reason {
                shed.push(ShedVersion {
                    key,
                    rank: version.rank,
                    payload: version.payload,
                    reason,
                    note: nack_note,
                });
            } else {
                consumed.push(version);
            }
        }
        // Before `shed` moves out, because a panic would leak it after that.
        drop(consumed);
        Ok((shed, left))
    }

    /// Takes out each held record whose held version leaves at the end of its set, in order.
    ///
    /// The others are unsettled, with no newer version. They are queued again where they are, because
    /// taking them out and putting them back costs far more.
    fn take_changed(&mut self) -> Vec<(String, Record<P, N>)> {
        let held = self.records.extract_if(.., |_, record| {
            if let State::Held {
                mark: Mark::Unsettled,
                deferred: None,
                ..
            } = record.state
            {
                record.state = State::Queued;
            }
            !record.is_queued()
        });
        let mut changed: Vec<_> = held.collect();
        changed.sort_by(|(a, x), (b, y)| (x.position, a).cmp(&(y.position, b)));
        changed
    }

    /// Returns the handle of the open held set, if there is one.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// assert_eq!(queue.open_held_set(), None);
    /// queue.pull(None)?;
    /// assert!(queue.open_held_set().is_some());
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    #[must_use]
    pub fn open_held_set(&self) -> Option<HeldSet> {
        self.open
            .then(|| HeldSet::new(&self.token, self.generation))
    }

    /// Returns a view of each held record, smallest position first and then by key.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// assert!(queue.held_records().is_empty());
    /// queue.pull(None)?;
    /// assert_eq!(queue.held_records()[0].key, "k1");
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    #[must_use]
    pub fn held_records(&self) -> Vec<HeldView<P>>
    where
        P: Clone,
    {
        let mut held: Vec<_> = self
            .records
            .iter()
            .filter(|(_, record)| !record.is_queued())
            .collect();
        held.sort_by_key(|(key, record)| (record.position, *key));
        held.into_iter()
            .map(|(key, record)| held_view(key, record))
            .collect()
    }

    /// Returns the number of keys that have a record.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.publish("k1".to_owned(), 2, 1, "v2")?;
    /// assert_eq!(queue.len(), 1);
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    #[must_use]
    pub fn len(&self) -> usize {
        self.records.len()
    }

    /// Returns the number of keys whose rank is remembered, whether or not they have a record now.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.pull(None)?;
    /// let held_set = queue.open_held_set().expect("the pull held k1");
    /// queue.ack(&held_set, "k1")?;
    /// assert_eq!(queue.remembered_key_count(), 0);
    /// queue.end(&held_set)?;
    /// assert_eq!(queue.remembered_key_count(), 1);
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    #[must_use]
    pub fn remembered_key_count(&self) -> usize {
        self.rank_memory.count()
    }

    /// Returns whether no key has a record.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let queue: RecordQueue<&str> = RecordQueue::new();
    /// assert!(queue.is_empty());
    /// ```
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.records.is_empty()
    }

    /// Returns whether `key` has a record.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// assert!(queue.contains_key("k1"));
    /// assert!(!queue.contains_key("k2"));
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    #[must_use]
    pub fn contains_key(&self, key: &str) -> bool {
        self.records.contains_key(key)
    }

    /// Returns each key that has a record, in no promised order.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// assert!(queue.keys().eq(["k1"]));
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    pub fn keys(&self) -> impl Iterator<Item = &str> {
        self.records.keys().map(String::as_str)
    }

    /// Returns a reference to each stored payload, once each, in no promised order.
    ///
    /// The specification has no such operation. A Python binding needs it to show the
    /// garbage collector every object the queue holds.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// assert!(queue.payloads().eq(&["v1"]));
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    pub fn payloads(&self) -> impl Iterator<Item = &P> {
        self.records.values().flat_map(|record| {
            let deferred = record.deferred().map(|deferred| &deferred.version.payload);
            iter::once(&record.version.payload).chain(deferred)
        })
    }

    /// Returns a reference to each stored note, once each, in no promised order.
    ///
    /// Like [`payloads`](Self::payloads), it is not in the specification, and is there for a
    /// Python binding's garbage collector.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let mut queue: RecordQueue<&str, &str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.pull(None)?;
    /// let held_set = queue.open_held_set().expect("the pull held k1");
    /// queue.nack(&held_set, "k1", Some("bad"))?;
    /// assert!(queue.notes().eq(&["bad"]));
    /// # Ok::<(), record_queue::Refusal>(())
    /// ```
    pub fn notes(&self) -> impl Iterator<Item = &N> {
        self.records
            .values()
            .filter_map(|record| match &record.state {
                State::Held { nack_note, .. } => nack_note.as_ref(),
                State::Queued => None,
            })
    }
}

fn held_view<P: Clone, N>(key: &str, record: &Record<P, N>) -> HeldView<P> {
    HeldView {
        key: key.to_owned(),
        rank: record.version.rank,
        payload: record.version.payload.clone(),
        mark: match record.state {
            State::Held { mark, .. } => mark,
            // A pull makes its views before it holds the records.
            State::Queued => Mark::Unsettled,
        },
    }
}

#[cfg(test)]
mod tests {
    use super::{Mark, RecordQueue};

    #[test]
    fn a_new_key_takes_any_arrival_as_its_position() {
        let arrivals = [5, 0, 0, -1, i64::MAX, i64::MIN];
        let mut queue: RecordQueue<()> = RecordQueue::new();
        for (key, arrival) in ('a'..).zip(arrivals) {
            queue
                .publish(key.to_string(), 1, arrival, ())
                .expect("accepted");
        }
        assert!(
            queue
                .records
                .values()
                .map(|record| record.position)
                .eq(arrivals)
        );
    }

    #[test]
    fn the_first_deferral_sets_the_deferred_position_and_later_versions_keep_it() {
        let mut queue: RecordQueue<()> = RecordQueue::new();
        let deferred_position = |queue: &RecordQueue<()>| {
            let deferred = queue.records["k1"].deferred();
            deferred.map(|deferred| deferred.position)
        };
        queue.publish("k1".to_owned(), 1, 7, ()).expect("a new key");
        assert_eq!(deferred_position(&queue), None);
        queue.pull(None).expect("no held set is open");
        assert_eq!(deferred_position(&queue), None);
        for (rank, arrival, expected) in [
            (0, 8, None),
            (1, 9, None),
            (3, 10, Some(10)),
            (4, 11, Some(10)),
            (2, 12, Some(10)),
            (4, 13, Some(10)),
        ] {
            drop(queue.publish("k1".to_owned(), rank, arrival, ()));
            assert_eq!(deferred_position(&queue), expected, "after rank {rank}");
            assert_eq!(queue.records["k1"].position, 7, "after rank {rank}");
        }
    }

    #[test]
    fn only_a_new_key_uses_the_arrival_while_queued() {
        let mut queue: RecordQueue<()> = RecordQueue::new();
        for (rank, arrival) in [(2, 7), (3, 8), (1, 9), (3, 10)] {
            drop(queue.publish("k1".to_owned(), rank, arrival, ()));
            assert_eq!(queue.records["k1"].position, 7, "after rank {rank}");
        }
    }

    #[test]
    fn a_remembered_rank_stays_until_the_new_record_of_its_key_leaves() {
        let mut queue: RecordQueue<()> = RecordQueue::new();
        let mut before = None;
        // The rank to pull, its mark, any newer rank to publish then, and the rank remembered after
        // the end.
        for (rank, mark, newer, after) in [
            (1, Mark::Acked, None, Some(1)),
            (2, Mark::Unsettled, None, Some(1)),
            (3, Mark::Unsettled, Some(4), Some(1)),
            (5, Mark::Acked, Some(6), Some(1)),
            (7, Mark::Nacked, Some(8), Some(1)),
            (9, Mark::Acked, None, Some(9)),
        ] {
            let publish = |queue: &mut RecordQueue<()>, rank| {
                let result = queue.publish("k1".to_owned(), rank, 0, ());
                result.expect("a higher rank");
            };
            publish(&mut queue, rank);
            queue.pull(None).expect("no held set is open");
            let held_set = queue.open_held_set().expect("k1 is held");
            if mark != Mark::Unsettled {
                let marked = queue.mark(&held_set, "k1", mark, None);
                marked.expect("k1 is held");
            }
            if let Some(newer) = newer {
                publish(&mut queue, newer);
            }
            assert_eq!(queue.rank_memory.last_rank("k1"), before, "{rank}");
            queue.end(&held_set).expect("the set is open");
            assert_eq!(queue.rank_memory.last_rank("k1"), after, "{rank}");
            before = after;
        }
    }
}
