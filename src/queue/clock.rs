//! The queue's time, in milliseconds since the Unix epoch.

use std::time::{SystemTime, UNIX_EPOCH};

use tokio::time::Instant;

/// Anchored monotonic (decision 0026): the wall clock is read once, at the start, and the
/// monotonic time elapsed since is added to it.
#[derive(Debug)]
pub(super) struct Clock {
    anchor: u64,
    started: Instant,
    /// The specification's `queue.latest`: the latest time an accepted action has used.
    latest: u64,
}

impl Clock {
    pub(super) fn start() -> Self {
        let wall = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap_or_default();
        Self {
            anchor: u64::try_from(wall.as_millis()).unwrap_or(u64::MAX),
            started: Instant::now(),
            latest: 0,
        }
    }

    /// The specification's `at = max(now, queue.latest)`. Reading it moves nothing, so a
    /// refused action may read it and leave no trace.
    pub(super) fn at(&self) -> u64 {
        let elapsed = u64::try_from(self.started.elapsed().as_millis()).unwrap_or(u64::MAX);
        self.anchor.saturating_add(elapsed).max(self.latest)
    }

    /// The specification's `ensures: queue.latest = at`.
    pub(super) const fn set_latest(&mut self, at: u64) {
        self.latest = at;
    }

    #[cfg(test)]
    pub(super) const fn latest(&self) -> u64 {
        self.latest
    }
}
