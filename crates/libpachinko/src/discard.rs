//! The versions that lost on rank.

use pocket::ShedReason;

use crate::clock::Timestamp;
use crate::payload::Payload;

/// A version that was shed because a higher rank won.
///
/// ```
/// use libpachinko::{Board, Config, FakeClock, Payload, ShedReason};
///
/// let mut board = Board::start(Config::default(), FakeClock::new())?;
/// for rank in [1, 2] {
///     let published = board.publish("tenant/a", "k1", rank, Payload::new(vec![7], None));
///     assert!(published.is_ok());
/// }
/// let discards: Vec<_> = board.discards().map(|it| (it.rank, it.reason)).collect();
/// assert_eq!(discards, [(1, ShedReason::Superseded)]);
/// # Ok::<(), libpachinko::ConfigError>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Discard {
    /// The key of the pocket that it was published to.
    pub pocket_key: String,
    /// The key of the record.
    pub key: String,
    /// The rank of the version.
    pub rank: i64,
    /// The payload of the version, whole.
    pub payload: Payload,
    /// Why it was shed. This is never [`ShedReason::Nacked`].
    pub reason: ShedReason,
    /// When it was shed, by the board's time.
    pub shed_at: Timestamp,
    /// When its time to live ends: `shed_at` and the config's `discard_ttl`, or the largest time.
    pub expires_at: Timestamp,
}
