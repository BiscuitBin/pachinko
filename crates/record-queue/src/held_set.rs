//! The handle of a held set.

use std::sync::Arc;

/// The handle of a held set: the records its pulls handed out, until the set ends.
///
/// Two handles are equal only if they name the same held set of the same queue.
///
/// ```
/// use record_queue::{PullOutcome, RecordQueue};
///
/// let mut queue: RecordQueue<&str> = RecordQueue::new();
/// queue.publish("k1".to_owned(), 1, 0, "v1")?;
/// let PullOutcome::Held { held_set, .. } = queue.pull(None)? else {
///     panic!("a record is queued");
/// };
/// assert_eq!(queue.open_held_set(), Some(held_set));
/// # Ok::<(), record_queue::Refusal>(())
/// ```
#[derive(Clone, Debug)]
pub struct HeldSet {
    token: Arc<()>,
    generation: u64,
}

impl HeldSet {
    pub(crate) fn new(token: &Arc<()>, generation: u64) -> Self {
        Self {
            token: Arc::clone(token),
            generation,
        }
    }

    /// Whether the queue that `token` marks opened this set.
    pub(crate) fn belongs_to(&self, token: &Arc<()>) -> bool {
        // `==` would compare the `()` inside, which is always equal.
        Arc::ptr_eq(&self.token, token)
    }
}

// Not derived: a derive would compare the tokens with `==`.
impl PartialEq for HeldSet {
    fn eq(&self, other: &Self) -> bool {
        self.belongs_to(&other.token) && self.generation == other.generation
    }
}

impl Eq for HeldSet {}

#[cfg(test)]
mod tests {
    use std::sync::Arc;

    use super::HeldSet;

    #[test]
    fn two_held_sets_of_one_queue_are_not_equal() {
        let token = Arc::new(());
        assert_eq!(HeldSet::new(&token, 0), HeldSet::new(&token, 0));
        assert_ne!(HeldSet::new(&token, 0), HeldSet::new(&token, 1));
    }
}
