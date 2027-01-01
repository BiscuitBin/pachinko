//! Where a queue keeps the rank at which each key last left it.

use std::collections::BTreeMap;
use std::fmt::Debug;
#[cfg(not(feature = "unbounded"))]
use std::panic::{RefUnwindSafe, UnwindSafe};

/// Which rank memory a queue is created with.
///
/// ```
/// use record_queue::{RankMemoryKind, RecordQueue};
///
/// let queue: RecordQueue<&str> = RecordQueue::with_rank_memory(RankMemoryKind::EveryKey);
/// assert_eq!(queue.remembered_key_count(), 0);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum RankMemoryKind {
    /// Remembers every key that left, for as long as the queue exists. Its size has no limit.
    EveryKey,
}

impl RankMemoryKind {
    pub(crate) fn create(self) -> Box<dyn RankMemory> {
        match self {
            Self::EveryKey => Box::new(RememberEveryKey::default()),
        }
    }
}

/// What `RankMemory` asks for today.
#[cfg(not(feature = "unbounded"))]
pub trait Bounds: Debug + Send + Sync + UnwindSafe + RefUnwindSafe {}
#[cfg(not(feature = "unbounded"))]
impl<T: Debug + Send + Sync + UnwindSafe + RefUnwindSafe> Bounds for T {}

/// What is left if `RecordQueue` may lose those traits.
#[cfg(feature = "unbounded")]
pub trait Bounds: Debug {}
#[cfg(feature = "unbounded")]
impl<T: Debug> Bounds for T {}

/// A rank memory that a queue is lent for one call and never stores.
pub trait LentRanks {
    /// As [`RankMemory::last_rank`].
    fn last_rank(&self, key: &str) -> Option<i64>;

    /// As [`RankMemory::remember`].
    fn remember(&mut self, key: &str, rank: i64);
}

/// The last rank of each key that left one queue.
///
/// Each bound is a trait that `RecordQueue` would lose without it.
pub trait RankMemory: Bounds {
    /// Returns the rank remembered for `key`. A memory may have forgotten it.
    fn last_rank(&self, key: &str) -> Option<i64>;

    /// Remembers `rank` for `key`, unless it remembers one that is as high.
    fn remember(&mut self, key: &str, rank: i64);

    /// Returns the number of keys whose rank is remembered.
    fn count(&self) -> usize;

    /// Returns a copy that shares nothing with this one.
    fn boxed_clone(&self) -> Box<dyn RankMemory>;
}

/// The memory of [`RankMemoryKind::EveryKey`].
#[derive(Clone, Debug, Default)]
struct RememberEveryKey(BTreeMap<String, i64>);

impl RankMemory for RememberEveryKey {
    fn last_rank(&self, key: &str) -> Option<i64> {
        self.0.get(key).copied()
    }

    fn remember(&mut self, key: &str, rank: i64) {
        if let Some(remembered) = self.0.get_mut(key) {
            *remembered = rank.max(*remembered);
        } else {
            self.0.insert(key.to_owned(), rank);
        }
    }

    fn count(&self) -> usize {
        self.0.len()
    }

    fn boxed_clone(&self) -> Box<dyn RankMemory> {
        Box::new(self.clone())
    }
}

#[cfg(test)]
mod tests {
    use super::{RankMemory, RememberEveryKey};

    #[test]
    fn a_key_keeps_its_own_highest_rank() {
        let mut memory = RememberEveryKey::default();
        assert_eq!((memory.last_rank("a"), memory.count()), (None, 0));
        // The key, the rank to remember, and then what is remembered for "a" and for "b".
        for (key, rank, a, b) in [
            ("a", i64::MIN, Some(i64::MIN), None),
            ("a", 5, Some(5), None),
            ("a", 5, Some(5), None),
            ("a", 4, Some(5), None),
            ("b", 3, Some(5), Some(3)),
            ("a", i64::MAX, Some(i64::MAX), Some(3)),
            ("a", i64::MIN, Some(i64::MAX), Some(3)),
        ] {
            memory.remember(key, rank);
            // Twice, because a read changes nothing.
            for _ in 0..2 {
                let ranks = ["a", "b", "c"].map(|key| memory.last_rank(key));
                assert_eq!(ranks, [a, b, None], "{key} at {rank}");
                assert_eq!(memory.count(), ranks.iter().flatten().count());
            }
        }
    }
}
