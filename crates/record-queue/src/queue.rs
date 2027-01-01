//! The record queue and the records it stores.

use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::iter;
use std::marker::PhantomData;
use std::mem;
use std::sync::Arc;

use crate::answer::{
    HeldView, Mark, PublishOutcome, PublishResult, PullOutcome, Refusal, ShedReason, ShedVersion,
};
use crate::held_set::HeldSet;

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
    records: BTreeMap<String, Record<P>>,
    /// Marks this queue's held sets as its own.
    token: Arc<()>,
    /// The generation of the open held set, or of the next one.
    generation: u64,
    /// Whether a held set is open. One is exactly while a record is held.
    open: bool,
    note: PhantomData<N>,
}

#[derive(Clone, Debug)]
struct Record<P> {
    /// The version a pull hands out, or has handed out.
    version: Version<P>,
    position: i64,
    state: State<P>,
}

#[derive(Clone, Debug)]
struct Version<P> {
    rank: i64,
    payload: P,
}

#[derive(Clone, Debug)]
enum State<P> {
    Queued,
    Held { deferred: Option<Deferred<P>> },
}

/// A newer version that waits behind the held one.
#[derive(Clone, Debug)]
struct Deferred<P> {
    version: Version<P>,
    /// The arrival of the first version deferred in this hold.
    #[cfg_attr(not(test), expect(dead_code, reason = "read by a hold's end in T97"))]
    position: i64,
}

impl<P> Record<P> {
    const fn is_queued(&self) -> bool {
        matches!(self.state, State::Queued)
    }

    const fn deferred(&self) -> Option<&Deferred<P>> {
        match &self.state {
            State::Held { deferred } => deferred.as_ref(),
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
            } => &mut deferred.version,
            State::Held { deferred } => {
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
            token: Arc::new(()),
            generation: self.generation,
            open: self.open,
            note: PhantomData,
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
    /// Creates an empty queue.
    ///
    /// ```
    /// use record_queue::RecordQueue;
    ///
    /// let queue: RecordQueue<&str> = RecordQueue::new();
    /// assert!(queue.is_empty());
    /// ```
    #[must_use]
    pub fn new() -> Self {
        Self {
            records: BTreeMap::new(),
            token: Arc::new(()),
            generation: 0,
            open: false,
            note: PhantomData,
        }
    }

    /// Publishes a version of `key`.
    ///
    /// The version replaces the stored one only if its rank is higher. If the stored one is held,
    /// it stays held and the new version waits behind it. Later ranks are compared with the waiting
    /// version, which a higher rank replaces.
    ///
    /// `arrival` places a new key among the others, smallest first. Any value is accepted, and it
    /// is used only when `key` has no record or the version is the first to wait behind a held one.
    ///
    /// # Errors
    ///
    /// [`Refusal::EqualRank`] if `rank` equals the newest stored rank of `key`.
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
        let version = Version { rank, payload };
        let Some(record) = self.records.get_mut(&key) else {
            self.records.insert(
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
        };
        let (outcome, reason, shed) = match rank.cmp(&record.newest_rank()) {
            Ordering::Equal => return Err(Refusal::EqualRank),
            Ordering::Less => (PublishOutcome::Stale, ShedReason::Stale, Some(version)),
            Ordering::Greater => (
                PublishOutcome::Superseded,
                ShedReason::Superseded,
                record.supersede(version, arrival),
            ),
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
            record.state = State::Held { deferred: None };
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

    /// Ends a held set, and queues its records again at their old positions.
    ///
    /// A held version with a newer one waiting behind it is shed, and the newer one is queued.
    /// Returns the shed versions, smallest position first and then by key. The queue keeps no copy.
    ///
    /// # Errors
    ///
    /// [`Refusal::WrongQueue`] if another queue opened the held set, or else
    /// [`Refusal::HeldSetEnded`] if it has ended.
    ///
    /// ```
    /// use record_queue::{RecordQueue, Refusal};
    ///
    /// let mut queue: RecordQueue<&str> = RecordQueue::new();
    /// queue.publish("k1".to_owned(), 1, 0, "v1")?;
    /// queue.pull(None)?;
    /// queue.publish("k1".to_owned(), 2, 1, "v2")?;
    /// let held_set = queue.open_held_set().expect("the pull held k1");
    /// let shed = queue.end(&held_set)?;
    /// assert_eq!(shed.len(), 1);
    /// assert_eq!(shed[0].payload, "v1");
    /// assert_eq!(queue.end(&held_set), Err(Refusal::HeldSetEnded));
    /// # Ok::<(), Refusal>(())
    /// ```
    pub fn end(&mut self, held_set: &HeldSet) -> Result<Vec<ShedVersion<P, N>>, Refusal> {
        self.check_open(held_set)?;
        let mut shed: Vec<_> = self
            .records
            .iter_mut()
            .filter_map(|(key, record)| {
                let state = mem::replace(&mut record.state, State::Queued);
                let State::Held { deferred } = state else {
                    return None;
                };
                let version = mem::replace(&mut record.version, deferred?.version);
                let shed = ShedVersion {
                    key: key.clone(),
                    rank: version.rank,
                    payload: version.payload,
                    reason: ShedReason::Superseded,
                    note: None,
                };
                Some((record.position, shed))
            })
            .collect();
        shed.sort_by(|(a, x), (b, y)| (a, &x.key).cmp(&(b, &y.key)));
        self.open = false;
        self.generation += 1;
        Ok(shed.into_iter().map(|(_, shed)| shed).collect())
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
}

fn held_view<P: Clone>(key: &str, record: &Record<P>) -> HeldView<P> {
    HeldView {
        key: key.to_owned(),
        rank: record.version.rank,
        payload: record.version.payload.clone(),
        mark: Mark::Unsettled,
    }
}

#[cfg(test)]
mod tests {
    use super::RecordQueue;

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
}
