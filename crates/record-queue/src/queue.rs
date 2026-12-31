//! The record queue and the records it stores.

use std::cmp::Ordering;
use std::collections::BTreeMap;
use std::marker::PhantomData;
use std::mem;

use crate::answer::{PublishOutcome, PublishResult, Refusal, ShedReason, ShedVersion};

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
#[derive(Clone, Debug)]
pub struct RecordQueue<P, N = ()> {
    records: BTreeMap<String, Record<P>>,
    note: PhantomData<N>,
}

#[derive(Clone, Debug)]
struct Record<P> {
    rank: i64,
    payload: P,
    #[cfg_attr(not(test), expect(dead_code, reason = "read by pull in T94"))]
    position: i64,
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
    pub const fn new() -> Self {
        Self {
            records: BTreeMap::new(),
            note: PhantomData,
        }
    }

    /// Publishes a version of `key`.
    ///
    /// The version replaces the stored one only if its rank is higher. `arrival` places a new
    /// key among the others, smallest first. Any value is accepted, and it is used only when
    /// `key` has no record.
    ///
    /// # Errors
    ///
    /// [`Refusal::EqualRank`] if `rank` equals the stored rank of `key`.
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
        let Some(record) = self.records.get_mut(&key) else {
            self.records.insert(
                key,
                Record {
                    rank,
                    payload,
                    position: arrival,
                },
            );
            return Ok(PublishResult {
                outcome: PublishOutcome::NewKey,
                shed: None,
            });
        };
        let (outcome, reason, rank, payload) = match rank.cmp(&record.rank) {
            Ordering::Equal => return Err(Refusal::EqualRank),
            Ordering::Less => (PublishOutcome::Stale, ShedReason::Stale, rank, payload),
            Ordering::Greater => (
                PublishOutcome::Superseded,
                ShedReason::Superseded,
                mem::replace(&mut record.rank, rank),
                mem::replace(&mut record.payload, payload),
            ),
        };
        let shed = ShedVersion {
            key,
            rank,
            payload,
            reason,
            note: None,
        };
        Ok(PublishResult {
            outcome,
            shed: Some(shed),
        })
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
        self.records.values().map(|record| &record.payload)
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
    fn only_a_new_key_uses_the_arrival() {
        let mut queue: RecordQueue<()> = RecordQueue::new();
        for (rank, arrival) in [(2, 7), (3, 8), (1, 9), (3, 10)] {
            drop(queue.publish("k1".to_owned(), rank, arrival, ()));
            assert_eq!(queue.records["k1"].position, 7, "after rank {rank}");
        }
    }
}
