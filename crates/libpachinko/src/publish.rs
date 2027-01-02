//! What a publisher gives a board, and what comes of it.

use pocket::ShedReason;

use crate::clock::Timestamp;
use crate::record_name::InvalidRecordName;

/// The bytes of a version, and the trace context sent with them. A board reads neither.
///
/// ```
/// assert_eq!(libpachinko::Payload::new(b"v1".to_vec(), None).bytes, b"v1");
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Payload {
    /// The bytes.
    pub bytes: Vec<u8>,
    /// The trace context, if one came with them. No other version takes it over.
    pub trace_context: Option<TraceContext>,
}

impl Payload {
    /// Makes a payload.
    ///
    /// ```
    /// assert_eq!(libpachinko::Payload::new(vec![], None).trace_context, None);
    /// ```
    #[must_use]
    pub const fn new(bytes: Vec<u8>, trace_context: Option<TraceContext>) -> Self {
        Self {
            bytes,
            trace_context,
        }
    }
}

/// A trace context, kept as it came.
///
/// ```
/// let trace_context = libpachinko::TraceContext::new("anything".to_owned(), None);
/// assert_eq!(trace_context.traceparent, "anything");
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct TraceContext {
    /// The `traceparent` value.
    pub traceparent: String,
    /// The `tracestate` value, if there is one.
    pub tracestate: Option<String>,
}

impl TraceContext {
    /// Makes a trace context.
    ///
    /// ```
    /// let trace_context = libpachinko::TraceContext::new("a".to_owned(), None);
    /// assert_eq!(trace_context.tracestate, None);
    /// ```
    #[must_use]
    pub const fn new(traceparent: String, tracestate: Option<String>) -> Self {
        Self {
            traceparent,
            tracestate,
        }
    }
}

/// What an accepted publish did.
///
/// ```
/// use libpachinko::PublishOutcome;
///
/// assert_ne!(PublishOutcome::Created, PublishOutcome::NewKey);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub enum PublishOutcome {
    /// It made the pocket, with this record in it.
    Created,
    /// It made the record, in a pocket that had none of this key.
    NewKey,
    /// It raised the record: the version took the place of a lower one.
    Superseded,
    /// It changed no record. The version became a discard, because its rank was too low.
    Stale,
}

/// Why a board refused a publish. Nothing has changed then.
///
/// ```
/// use libpachinko::Refusal;
///
/// let text = Refusal::EqualRank.to_string();
/// assert_eq!(text, "the rank equals the highest one accepted for this key in this pocket");
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum Refusal {
    /// The two keys name no record.
    #[error("{0}")]
    InvalidRecordName(InvalidRecordName),
    /// The rank equals the highest one accepted for this key in this pocket.
    #[error("the rank equals the highest one accepted for this key in this pocket")]
    EqualRank,
}

/// A version that a board shed, because another one has a higher rank.
///
/// ```
/// use libpachinko::{Board, Config, FakeClock, Payload, ShedReason};
///
/// let mut board = Board::start(Config::default(), FakeClock::new())?;
/// for rank in [1, 2] {
///     assert!(board.publish("tenant/a", "k1", rank, Payload::new(vec![], None)).is_ok());
/// }
/// let discards: Vec<_> = board.discards().map(|it| (it.rank, it.reason)).collect();
/// assert_eq!(discards, [(1, ShedReason::Superseded)]);
/// # Ok::<(), libpachinko::ConfigError>(())
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Discard {
    /// The key of the pocket.
    pub pocket_key: String,
    /// The key of the record.
    pub key: String,
    /// The rank of the version.
    pub rank: i64,
    /// The payload of the version.
    pub payload: Payload,
    /// Why it was shed. This is never [`ShedReason::Nacked`].
    pub reason: ShedReason,
    /// The board's time when it was shed.
    pub shed_at: Timestamp,
    /// The config's `discard_ttl` after that, or the largest time.
    pub expires_at: Timestamp,
}
