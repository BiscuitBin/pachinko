//! The specification's names and values: the id a consumer sends, which pocket and
//! key a record has, its rank and payload, a held record as a batch carries it and,
//! with its mark, as the lease read shows it, and the id of a lease, the fencing
//! token every ack, nack, renew and release carries back, with the one text form
//! the wire carries it in.

use std::fmt;
use std::str::FromStr;

use crate::trace_context::TraceContext;

/// Declares a newtype over `String` that names something in the specification.
macro_rules! name {
    ($(#[$doc:meta])* $name:ident, $example:literal) => {
        $(#[$doc])*
        ///
        /// ```
        #[doc = concat!("use libpachinko::", stringify!($name), ";")]
        #[doc = concat!("let name = ", stringify!($name), "::new(\"", $example, "\");")]
        #[doc = concat!("assert_eq!(name.as_str(), \"", $example, "\");")]
        #[doc = concat!("assert_eq!(name.to_string(), \"", $example, "\");")]
        #[doc = concat!("assert_eq!(name, ", stringify!($name), "::from(\"", $example, "\"));")]
        /// ```
        #[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
        #[non_exhaustive]
        pub struct $name(String);

        impl $name {
            /// The name, from any string.
            ///
            /// ```
            #[doc = concat!("use libpachinko::", stringify!($name), ";")]
            #[doc = concat!("let name = ", stringify!($name), "::new(String::from(\"", $example, "\"));")]
            #[doc = concat!("assert_eq!(name.as_str(), \"", $example, "\");")]
            /// ```
            #[must_use]
            pub fn new(name: impl Into<String>) -> Self {
                Self(name.into())
            }

            /// The name as text.
            ///
            /// ```
            #[doc = concat!("use libpachinko::", stringify!($name), ";")]
            #[doc = concat!("assert_eq!(", stringify!($name), "::new(\"", $example, "\").as_str(), \"", $example, "\");")]
            /// ```
            #[must_use]
            pub fn as_str(&self) -> &str {
                &self.0
            }
        }

        impl From<&str> for $name {
            fn from(name: &str) -> Self {
                Self::new(name)
            }
        }

        impl From<String> for $name {
            fn from(name: String) -> Self {
                Self(name)
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str(&self.0)
            }
        }
    };
}

name!(
    /// A consumer id: the caller supplies it with each pull, ack, nack, renew and
    /// release, and nothing registers it, so one is accepted the first time it is
    /// sent (`ConsumerIdAcceptedOnFirstUse`). One id holds at most one active lease
    /// (`OneActiveLeasePerConsumer`), so two callers that send the same id share
    /// that lease, and nothing tells them apart.
    ConsumerId,
    "c1"
);
name!(
    /// A pocket's key, unique in the queue (`OnePocketPerKey`).
    ///
    /// Construction accepts any string so `ack` and `nack` preserve
    /// `LeaseActionRefusals` order over arbitrary submitted keys; [`Queue::publish`](crate::Queue::publish)
    /// validates the `(pocket_key, record_key)` pair with [`validate_record_name`]
    /// (and [`validate_pocket_key`] checks a pocket key on its own).
    PocketKey,
    "tenant-a"
);
name!(
    /// A record's key, unique in its pocket (`OneRecordPerKeyPerPocket`).
    ///
    /// Construction accepts any string so `ack` and `nack` preserve
    /// `LeaseActionRefusals` order over arbitrary submitted keys; [`Queue::publish`](crate::Queue::publish)
    /// validates the `(pocket_key, record_key)` pair with [`validate_record_name`].
    RecordKey,
    "k1"
);

/// Maximum UTF-8 byte length of a full record name `pocket_key + "/" + record_key`
/// (`valid_record_name`, decision 0030).
///
/// ```
/// assert_eq!(libpachinko::MAX_RECORD_NAME_BYTES, 1_024);
/// ```
pub const MAX_RECORD_NAME_BYTES: usize = 1_024;

/// Which rule [`validate_record_name`] or [`validate_pocket_key`] broke first
/// (decision 0030).
///
/// Checked in a fixed order: `pocket_key` (non-empty, then each `/`-separated
/// segment left to right for non-empty, NUL/CR/LF and `.`/`..`), then
/// `record_key` (non-empty, no `/`, NUL/CR/LF and not `.`/`..`), then total
/// UTF-8 byte length (`pocket_key.len() + 1 + record_key.len() <= 1_024`).
///
/// ```
/// use libpachinko::{RecordNameError, validate_record_name};
///
/// assert_eq!(validate_record_name("", "k"), Err(RecordNameError::EmptyPocketKey));
/// assert_eq!(validate_record_name("a//b", "k"), Err(RecordNameError::EmptyPocketSegment));
/// assert_eq!(validate_record_name("a/.", "k"), Err(RecordNameError::DotPocketSegment));
/// assert_eq!(validate_record_name("a", "b/c"), Err(RecordNameError::SlashInRecordKey));
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, thiserror::Error)]
#[non_exhaustive]
pub enum RecordNameError {
    /// `pocket_key` is empty.
    #[error("pocket key must not be empty")]
    EmptyPocketKey,
    /// `pocket_key` starts with `/`, ends with `/` or contains `//`.
    #[error("pocket key must not have an empty '/' segment")]
    EmptyPocketSegment,
    /// A segment of `pocket_key` contains NUL (`\0`), CR (`\r`) or LF (`\n`).
    #[error("pocket key must not contain NUL, CR or LF")]
    ForbiddenPocketChar,
    /// A segment of `pocket_key` is `.` or `..`.
    #[error("pocket key must not contain a '.' or '..' segment")]
    DotPocketSegment,
    /// `record_key` is empty.
    #[error("record key must not be empty")]
    EmptyRecordKey,
    /// `record_key` contains `/`.
    #[error("record key must not contain '/'")]
    SlashInRecordKey,
    /// `record_key` contains NUL (`\0`), CR (`\r`) or LF (`\n`).
    #[error("record key must not contain NUL, CR or LF")]
    ForbiddenRecordChar,
    /// `record_key` is `.` or `..`.
    #[error("record key must not be '.' or '..'")]
    DotRecordKey,
    /// `pocket_key.len() + 1 + record_key.len()` exceeds [`MAX_RECORD_NAME_BYTES`].
    #[error("record name is {bytes} UTF-8 bytes, exceeding the {max}-byte limit")]
    TooLong {
        /// The full name's UTF-8 byte length (`pocket_key.len() + 1 + record_key.len()`).
        bytes: usize,
        /// The maximum allowed UTF-8 byte length ([`MAX_RECORD_NAME_BYTES`]).
        max: usize,
    },
}

/// Whether `segment` contains NUL, CR or LF.
fn has_forbidden_name_char(segment: &str) -> bool {
    segment
        .bytes()
        .any(|byte| matches!(byte, b'\0' | b'\r' | b'\n'))
}

/// Checks `pocket_key` alone: non-empty, then each `/`-separated segment left
/// to right for non-empty, NUL/CR/LF and `.`/`..`.
fn validate_pocket_segments(pocket_key: &str) -> Result<(), RecordNameError> {
    if pocket_key.is_empty() {
        return Err(RecordNameError::EmptyPocketKey);
    }
    for segment in pocket_key.split('/') {
        if segment.is_empty() {
            return Err(RecordNameError::EmptyPocketSegment);
        }
        if has_forbidden_name_char(segment) {
            return Err(RecordNameError::ForbiddenPocketChar);
        }
        if segment == "." || segment == ".." {
            return Err(RecordNameError::DotPocketSegment);
        }
    }
    Ok(())
}

/// Checks `record_key` alone: non-empty, no `/`, no NUL/CR/LF and not `.`/`..`.
fn validate_record_key_part(record_key: &str) -> Result<(), RecordNameError> {
    if record_key.is_empty() {
        return Err(RecordNameError::EmptyRecordKey);
    }
    if record_key.contains('/') {
        return Err(RecordNameError::SlashInRecordKey);
    }
    if has_forbidden_name_char(record_key) {
        return Err(RecordNameError::ForbiddenRecordChar);
    }
    if record_key == "." || record_key == ".." {
        return Err(RecordNameError::DotRecordKey);
    }
    Ok(())
}

/// Checks whether `(pocket_key, record_key)` is a valid record name
/// (`valid_record_name`, decision 0030), without allocating.
///
/// Rules are checked in fixed order: `pocket_key` (non-empty, then each
/// `/`-separated segment left to right for non-empty, NUL/CR/LF and `.`/`..`),
/// then `record_key` (non-empty, no `/`, NUL/CR/LF and not `.`/`..`), then the
/// full name's UTF-8 byte length (`pocket_key.len() + 1 + record_key.len() <=
/// MAX_RECORD_NAME_BYTES`). No normalisation is performed.
///
/// # Errors
///
/// Returns the first [`RecordNameError`] broken in the order above.
///
/// ```
/// use libpachinko::{MAX_RECORD_NAME_BYTES, RecordNameError, validate_record_name};
///
/// assert_eq!(validate_record_name("tenant-a/2026", "k1"), Ok(()));
/// assert_eq!(
///     validate_record_name("a", "b/c"),
///     Err(RecordNameError::SlashInRecordKey)
/// );
/// let long = "k".repeat(MAX_RECORD_NAME_BYTES - 1);
/// assert_eq!(
///     validate_record_name("a", &long),
///     Err(RecordNameError::TooLong { bytes: MAX_RECORD_NAME_BYTES + 1, max: MAX_RECORD_NAME_BYTES })
/// );
/// ```
pub fn validate_record_name(pocket_key: &str, record_key: &str) -> Result<(), RecordNameError> {
    validate_pocket_segments(pocket_key)?;
    validate_record_key_part(record_key)?;
    let bytes = pocket_key
        .len()
        .saturating_add(1)
        .saturating_add(record_key.len());
    if bytes > MAX_RECORD_NAME_BYTES {
        return Err(RecordNameError::TooLong {
            bytes,
            max: MAX_RECORD_NAME_BYTES,
        });
    }
    Ok(())
}

/// Checks whether `pocket_key` can form a valid record name with some record
/// key (`valid_pocket_key(p) = valid_record_name(p, "x")`, decision 0030).
///
/// # Errors
///
/// Returns the first [`RecordNameError`] broken by `validate_record_name(pocket_key, "x")`.
///
/// ```
/// use libpachinko::{MAX_RECORD_NAME_BYTES, RecordNameError, validate_pocket_key};
///
/// assert_eq!(validate_pocket_key("tenant-a/2026"), Ok(()));
/// assert_eq!(validate_pocket_key("a//b"), Err(RecordNameError::EmptyPocketSegment));
/// let too_long = "p".repeat(MAX_RECORD_NAME_BYTES - 1);
/// assert_eq!(
///     validate_pocket_key(&too_long),
///     Err(RecordNameError::TooLong { bytes: MAX_RECORD_NAME_BYTES + 1, max: MAX_RECORD_NAME_BYTES })
/// );
/// ```
pub fn validate_pocket_key(pocket_key: &str) -> Result<(), RecordNameError> {
    validate_record_name(pocket_key, "x")
}

/// The publisher-supplied order between the versions of one key; higher wins.
///
/// The specification bounds a rank to signed 64-bit integers (`valid_rank`:
/// `-2^63` to `2^63 - 1`, `-9223372036854775808` to `9223372036854775807`). It
/// orders like the `i64` it holds, negatives and zero included.
/// `RecordRankInRange`, `HeldRankInRange`, `SupersededRankInRange`,
/// `DeadLetterRankInRange` and the five `Publish` rules' `valid_rank(rank)`
/// guard (`PublishRefusals`, `RankOutOfRange`, decision 0025) hold by type: no
/// out-of-range rank can be constructed in Rust.
///
/// ```
/// use libpachinko::Rank;
/// assert!(Rank::new(2) > Rank::new(1));
/// assert!(Rank::new(-1) < Rank::new(0));
/// assert_eq!(Rank::new(-3).get(), -3);
/// assert_eq!(Rank::new(-9_223_372_036_854_775_808).get(), i64::MIN);
/// assert_eq!(Rank::new(9_223_372_036_854_775_807).get(), i64::MAX);
/// ```
///
/// A rank outside signed 64-bit range does not compile: the literal one past
/// either endpoint fails the deny-by-default `overflowing_literals` lint, while
/// the endpoints themselves compile above.
///
/// ```compile_fail
/// // scenario: S112
/// // obligation: guarantee.PublishRefusals
/// // obligation: rule-failure.PublishIntoNewPocket.1
/// // obligation: rule-failure.PublishNewKey.1
/// // obligation: rule-failure.Supersede.1
/// // obligation: rule-failure.DeferBehindHeldVersion.1
/// // obligation: rule-failure.DropStalePublish.1
/// // obligation: invariant.Record.RecordRankInRange
/// // obligation: invariant.Record.HeldRankInRange
/// // obligation: invariant.SupersededRecord.SupersededRankInRange
/// // obligation: invariant.DeadLetter.DeadLetterRankInRange
/// let _ = libpachinko::Rank::new(9_223_372_036_854_775_808);
/// ```
///
/// ```compile_fail
/// let _ = libpachinko::Rank::new(-9_223_372_036_854_775_809);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub struct Rank(i64);

impl Rank {
    /// The rank with the given value.
    ///
    /// ```
    /// use libpachinko::Rank;
    /// assert_eq!(Rank::new(i64::MIN).get(), i64::MIN);
    /// assert_eq!(Rank::new(i64::MAX).get(), i64::MAX);
    /// ```
    #[must_use]
    pub const fn new(rank: i64) -> Self {
        Self(rank)
    }

    /// The rank's value.
    ///
    /// ```
    /// use libpachinko::Rank;
    /// assert_eq!(Rank::new(7).get(), 7);
    /// ```
    #[must_use]
    pub const fn get(self) -> i64 {
        self.0
    }
}

impl fmt::Display for Rank {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}", self.0)
    }
}

/// The opaque bytes a record carries; pachinko never reads them.
///
/// ```
/// use libpachinko::Payload;
/// let payload = Payload::from(b"hello".as_slice());
/// assert_eq!(payload.as_ref(), b"hello");
/// assert_eq!(payload.into_bytes(), b"hello".to_vec());
/// ```
#[derive(Clone, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub struct Payload(Vec<u8>);

impl Payload {
    /// The payload carrying `bytes`.
    ///
    /// ```
    /// use libpachinko::Payload;
    /// assert_eq!(Payload::new(vec![1, 2]).as_ref(), &[1, 2]);
    /// ```
    #[must_use]
    pub const fn new(bytes: Vec<u8>) -> Self {
        Self(bytes)
    }

    /// The bytes, by value.
    ///
    /// ```
    /// use libpachinko::Payload;
    /// assert_eq!(Payload::new(vec![9]).into_bytes(), vec![9]);
    /// ```
    #[must_use]
    pub fn into_bytes(self) -> Vec<u8> {
        self.0
    }
}

impl AsRef<[u8]> for Payload {
    fn as_ref(&self) -> &[u8] {
        &self.0
    }
}

impl From<Vec<u8>> for Payload {
    fn from(bytes: Vec<u8>) -> Self {
        Self(bytes)
    }
}

impl From<&[u8]> for Payload {
    fn from(bytes: &[u8]) -> Self {
        Self(bytes.to_vec())
    }
}

/// One published version of a record: its [`Rank`], opaque [`Payload`] bytes,
/// and optional [`TraceContext`] (decision 0033).
///
/// Grouping the three fields keeps every carrier and [`PocketRecords`](crate::records::PocketRecords)
/// step moving a version's content as one unit with no context-dropping
/// default.
///
/// ```
/// use libpachinko::{Payload, Rank, TraceContext, Version};
///
/// let ctx = TraceContext::new("00-aaaa-bbbb-01", Some(String::from("k=v"))).unwrap();
/// let version = Version::new(Rank::new(2), Payload::from(b"hi".as_slice()), Some(ctx.clone()));
/// assert_eq!(version.rank, Rank::new(2));
/// assert_eq!(version.payload.as_ref(), b"hi");
/// assert_eq!(version.trace_context, Some(ctx));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct Version {
    /// The publisher-supplied order between versions of one key; higher wins.
    ///
    /// ```
    /// use libpachinko::{Payload, Rank, Version};
    ///
    /// let version = Version::new(Rank::new(4), Payload::default(), None);
    /// assert_eq!(version.rank, Rank::new(4));
    /// ```
    pub rank: Rank,
    /// The opaque bytes carried with this version.
    ///
    /// ```
    /// use libpachinko::{Payload, Rank, Version};
    ///
    /// let version = Version::new(Rank::new(1), Payload::from(b"ok".as_slice()), None);
    /// assert_eq!(version.payload.as_ref(), b"ok");
    /// ```
    pub payload: Payload,
    /// Optional caller-supplied trace context carried verbatim with this version.
    ///
    /// ```
    /// use libpachinko::{Payload, Rank, TraceContext, Version};
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// let version = Version::new(Rank::new(1), Payload::default(), Some(ctx.clone()));
    /// assert_eq!(version.trace_context, Some(ctx));
    /// ```
    pub trace_context: Option<TraceContext>,
}

impl Version {
    /// A version carrying `rank`, `payload` and optional `trace_context`.
    ///
    /// ```
    /// use libpachinko::{Payload, Rank, TraceContext, Version};
    ///
    /// const EMPTY: Version = Version::new(Rank::new(7), Payload::new(Vec::new()), None);
    /// assert_eq!(EMPTY.rank.get(), 7);
    /// assert_eq!(EMPTY.payload.as_ref(), b"");
    /// assert_eq!(EMPTY.trace_context, None);
    ///
    /// let ctx = TraceContext::new("tp", Some(String::from("a=1"))).unwrap();
    /// let traced = Version::new(Rank::new(8), Payload::from(b"x".as_slice()), Some(ctx.clone()));
    /// assert_eq!(traced.trace_context, Some(ctx));
    /// ```
    #[must_use]
    pub const fn new(rank: Rank, payload: Payload, trace_context: Option<TraceContext>) -> Self {
        Self {
            rank,
            payload,
            trace_context,
        }
    }
}

/// A held record as a pull's batch carries it: the key and the held
/// [`Version`]. The lease read shows it with its mark, as a [`MarkedRecord`].
///
/// ```
/// use libpachinko::{HeldRecord, Payload, Rank, RecordKey, Version};
///
/// let version = Version::new(Rank::new(2), Payload::default(), None);
/// let held = HeldRecord::new(RecordKey::new("k"), version.clone());
/// assert_eq!(held.key.as_str(), "k");
/// assert_eq!(held.version, version);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct HeldRecord {
    /// The record key.
    pub key: RecordKey,
    /// The version handed out (`rank`, `payload` and optional `trace_context`).
    ///
    /// ```
    /// use libpachinko::{HeldRecord, Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// let held = HeldRecord::new(
    ///     RecordKey::new("k"),
    ///     Version::new(Rank::new(2), Payload::default(), Some(ctx.clone())),
    /// );
    /// assert_eq!(held.version.trace_context, Some(ctx));
    /// ```
    pub version: Version,
}

impl HeldRecord {
    /// A held record with these parts.
    ///
    /// ```
    /// use libpachinko::{HeldRecord, Payload, Rank, RecordKey, Version};
    ///
    /// let version = Version::new(Rank::new(7), Payload::default(), None);
    /// assert_eq!(HeldRecord::new(RecordKey::new("k"), version).version.rank.get(), 7);
    /// ```
    #[must_use]
    pub const fn new(key: RecordKey, version: Version) -> Self {
        Self { key, version }
    }
}

/// What the consumer has said of a held record under its lease: nothing yet, an
/// ack or a nack. The first mark stands until the lease ends (`AckMarksRecord`,
/// `NackMarksRecord`).
///
/// ```
/// use libpachinko::Mark;
/// assert_ne!(Mark::Unsettled, Mark::Acked);
/// assert_ne!(Mark::Acked, Mark::Nacked);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub enum Mark {
    /// Neither acked nor nacked under the lease.
    Unsettled,
    /// Acked under the lease.
    Acked,
    /// Nacked under the lease.
    Nacked,
}

/// A held record as the lease read shows it: the key, the held [`Version`] and
/// the record's [`Mark`].
///
/// ```
/// use libpachinko::{Mark, MarkedRecord, Payload, Rank, RecordKey, Version};
///
/// let version = Version::new(Rank::new(2), Payload::default(), None);
/// let marked = MarkedRecord::new(RecordKey::new("k"), version.clone(), Mark::Acked);
/// assert_eq!(marked.key.as_str(), "k");
/// assert_eq!((&marked.version, marked.mark), (&version, Mark::Acked));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct MarkedRecord {
    /// The record key.
    pub key: RecordKey,
    /// The version handed out (`rank`, `payload` and optional `trace_context`).
    ///
    /// ```
    /// use libpachinko::{Mark, MarkedRecord, Payload, Rank, RecordKey, TraceContext, Version};
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// let marked = MarkedRecord::new(
    ///     RecordKey::new("k"),
    ///     Version::new(Rank::new(2), Payload::default(), Some(ctx.clone())),
    ///     Mark::Acked,
    /// );
    /// assert_eq!(marked.version.trace_context, Some(ctx));
    /// ```
    pub version: Version,
    /// What the consumer has said of it.
    pub mark: Mark,
}

impl MarkedRecord {
    /// A marked record with these parts.
    ///
    /// ```
    /// use libpachinko::{Mark, MarkedRecord, Payload, Rank, RecordKey, Version};
    ///
    /// let version = Version::new(Rank::new(7), Payload::default(), None);
    /// let marked = MarkedRecord::new(RecordKey::new("k"), version, Mark::Unsettled);
    /// assert_eq!((marked.version.rank.get(), marked.mark), (7, Mark::Unsettled));
    /// ```
    #[must_use]
    pub const fn new(key: RecordKey, version: Version, mark: Mark) -> Self {
        Self { key, version, mark }
    }
}

/// The identity of one lease: a version 7 UUID (`u128`), opaque to its holder.
///
/// It is written as a 36-character hyphenated lower-case UUID (`8-4-4-4-12`
/// lower-case hexadecimal digits), which is how the wire carries it, and parsed
/// back from strictly that form: upper-case or mixed-case digits, an unhyphenated
/// string, a misplaced hyphen, another length or a non-hex character are refused.
/// Any well-formed 36-character hyphenated lower-case UUID parses, whatever its
/// version or variant, so a route can look it up and refuse it as not active.
///
/// ```
/// use libpachinko::LeaseId;
///
/// let id = LeaseId::from_u128(0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f);
/// assert_eq!(id.to_string(), "017f22e2-79b0-7cc3-98c4-dc0c0c07398f");
/// assert_eq!(id.to_string().parse::<LeaseId>(), Ok(id));
/// assert!(id.is_uuid_v7());
/// assert!("017f22e279b07cc398c4dc0c0c07398f".parse::<LeaseId>().is_err());
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub struct LeaseId(u128);

impl LeaseId {
    /// The lease id with the given 128 bits.
    ///
    /// ```
    /// use libpachinko::LeaseId;
    /// assert_eq!(LeaseId::from_u128(7).as_u128(), 7);
    /// ```
    #[must_use]
    pub const fn from_u128(bits: u128) -> Self {
        Self(bits)
    }

    /// The id's 128 bits.
    ///
    /// ```
    /// use libpachinko::LeaseId;
    /// assert_eq!(LeaseId::from_u128(9).as_u128(), 9);
    /// ```
    #[must_use]
    pub const fn as_u128(self) -> u128 {
        self.0
    }

    /// Whether the 128 bits carry RFC 9562 version 7 (`ver = 0b0111`, bits 48..51)
    /// and variant `0b10` (`var = 0b10`, bits 64..65).
    ///
    /// ```
    /// use libpachinko::LeaseId;
    ///
    /// let v7: LeaseId = "017f22e2-79b0-7cc3-98c4-dc0c0c07398f".parse().unwrap();
    /// let v4: LeaseId = "01234567-89ab-4def-8123-456789abcdef".parse().unwrap();
    /// assert!(v7.is_uuid_v7());
    /// assert!(!v4.is_uuid_v7());
    /// assert!(!LeaseId::from_u128(0).is_uuid_v7());
    /// ```
    #[must_use]
    pub const fn is_uuid_v7(self) -> bool {
        ((self.0 >> 76) & 0xf) == 0b0111 && ((self.0 >> 62) & 0x3) == 0b10
    }
}

impl fmt::Display for LeaseId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        let bits = self.0;
        write!(
            f,
            "{:08x}-{:04x}-{:04x}-{:04x}-{:012x}",
            bits >> 96,
            (bits >> 80) & 0xffff,
            (bits >> 64) & 0xffff,
            (bits >> 48) & 0xffff,
            bits & 0xffff_ffff_ffff,
        )
    }
}

/// Why a text is not a lease id.
///
/// ```
/// use libpachinko::{LeaseId, ParseLeaseIdError};
/// assert_eq!("xyz".parse::<LeaseId>(), Err(ParseLeaseIdError::Malformed));
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, thiserror::Error)]
#[non_exhaustive]
pub enum ParseLeaseIdError {
    /// The text is not a 36-character hyphenated lower-case UUID (`8-4-4-4-12`).
    #[error("a lease id is a 36-character hyphenated lower-case UUID (8-4-4-4-12)")]
    Malformed,
}

impl FromStr for LeaseId {
    type Err = ParseLeaseIdError;

    fn from_str(text: &str) -> Result<Self, Self::Err> {
        let bytes = text.as_bytes();
        if bytes.len() != 36
            || bytes[8] != b'-'
            || bytes[13] != b'-'
            || bytes[18] != b'-'
            || bytes[23] != b'-'
        {
            return Err(ParseLeaseIdError::Malformed);
        }
        let mut bits: u128 = 0;
        for (index, &byte) in bytes.iter().enumerate() {
            if matches!(index, 8 | 13 | 18 | 23) {
                continue;
            }
            let nibble = match byte {
                b'0'..=b'9' => byte - b'0',
                b'a'..=b'f' => byte - b'a' + 10,
                _ => return Err(ParseLeaseIdError::Malformed),
            };
            bits = (bits << 4) | u128::from(nibble);
        }
        Ok(Self(bits))
    }
}

#[cfg(test)]
mod tests {
    use super::{
        ConsumerId, HeldRecord, LeaseId, MAX_RECORD_NAME_BYTES, Mark, MarkedRecord,
        ParseLeaseIdError, Payload, PocketKey, Rank, RecordKey, RecordNameError,
        validate_pocket_key, validate_record_name,
    };

    #[test]
    fn names_convert_from_text_and_display_as_it() {
        assert_eq!(ConsumerId::from(String::from("c")).as_str(), "c");
        assert_eq!(ConsumerId::new("c").to_string(), "c");
        assert!(PocketKey::from("a") < PocketKey::from("b"));
        assert_eq!(RecordKey::new(String::from("k")), RecordKey::from("k"));
    }

    #[test]
    fn validate_record_name_accepts_valid_shapes_and_boundary_lengths() {
        for (pocket, record) in [
            ("a", "k"),
            ("tenant-a/2026/orders", "order:1"),
            ("a/.hidden/..foo/...", ".bar"),
            ("a\\b", "c\\d"),
            (" a ", " k "),
            ("A", "a"),
            ("x%2Fy", "%2F"),
            ("my-bucket/2026/ünïcode 😀", "key αβ 1"),
        ] {
            assert_eq!(
                validate_record_name(pocket, record),
                Ok(()),
                "({pocket:?}, {record:?})"
            );
            assert_eq!(validate_pocket_key(pocket), Ok(()), "{pocket:?}");
        }
        let max_pocket = "p".repeat(MAX_RECORD_NAME_BYTES - 2);
        assert_eq!(validate_record_name(&max_pocket, "k"), Ok(()));
        assert_eq!(validate_pocket_key(&max_pocket), Ok(()));
        // 255 * 4-byte emoji = 1020 bytes + "/" (1) + "a" (1) = 1022 <= 1024; + "abc" = 1024.
        let emoji_pocket = "😀".repeat(255);
        assert_eq!(validate_record_name(&emoji_pocket, "abc"), Ok(()));
    }

    #[test]
    fn validate_record_name_reports_first_broken_rule_in_documented_order() {
        let cases: &[(&str, &str, RecordNameError)] = &[
            ("", "", RecordNameError::EmptyPocketKey),
            ("", "a/b", RecordNameError::EmptyPocketKey),
            ("/a", "", RecordNameError::EmptyPocketSegment),
            ("a/", "", RecordNameError::EmptyPocketSegment),
            ("a//b", ".", RecordNameError::EmptyPocketSegment),
            ("a\0b/.", "", RecordNameError::ForbiddenPocketChar),
            ("a\rb", "k", RecordNameError::ForbiddenPocketChar),
            ("a\nb", "k", RecordNameError::ForbiddenPocketChar),
            ("a/\n/.", "k", RecordNameError::ForbiddenPocketChar),
            (".", "", RecordNameError::DotPocketSegment),
            ("..", "k", RecordNameError::DotPocketSegment),
            ("a/./b", "k", RecordNameError::DotPocketSegment),
            ("a/../b", "k", RecordNameError::DotPocketSegment),
            ("./", "k", RecordNameError::DotPocketSegment),
            ("a", "", RecordNameError::EmptyRecordKey),
            ("a", "b/c", RecordNameError::SlashInRecordKey),
            ("a", "b/\0", RecordNameError::SlashInRecordKey),
            ("a", "k\0", RecordNameError::ForbiddenRecordChar),
            ("a", "k\r", RecordNameError::ForbiddenRecordChar),
            ("a", "k\n", RecordNameError::ForbiddenRecordChar),
            ("a", ".", RecordNameError::DotRecordKey),
            ("a", "..", RecordNameError::DotRecordKey),
        ];
        for &(pocket, record, expected) in cases {
            assert_eq!(
                validate_record_name(pocket, record),
                Err(expected),
                "({pocket:?}, {record:?})"
            );
            assert_ne!(expected.to_string(), "");
        }
    }

    #[test]
    fn validate_record_name_checks_utf8_byte_length_after_syntax() {
        let too_long_pocket = "p".repeat(MAX_RECORD_NAME_BYTES - 1);
        let too_long_record = "k".repeat(MAX_RECORD_NAME_BYTES - 1);
        let emoji_over = "😀".repeat(256); // 1024 bytes + "/" + "a" = 1026 bytes
        let over_one = RecordNameError::TooLong {
            bytes: MAX_RECORD_NAME_BYTES + 1,
            max: MAX_RECORD_NAME_BYTES,
        };
        assert_eq!(validate_record_name(&too_long_pocket, "k"), Err(over_one));
        assert_eq!(validate_record_name("a", &too_long_record), Err(over_one));
        // Two keys that are each valid in another name, too long only together.
        let longest_pocket = "p".repeat(MAX_RECORD_NAME_BYTES - 2);
        assert_eq!(validate_record_name(&longest_pocket, "x"), Ok(()));
        assert_eq!(validate_record_name("x", "ab"), Ok(()));
        assert_eq!(validate_record_name(&longest_pocket, "ab"), Err(over_one));
        // An empty record key is refused even where the bytes would fit exactly.
        assert_eq!(
            validate_record_name(&too_long_pocket, ""),
            Err(RecordNameError::EmptyRecordKey)
        );
        assert_eq!(
            validate_record_name(&emoji_over, "a"),
            Err(RecordNameError::TooLong {
                bytes: 1_026,
                max: MAX_RECORD_NAME_BYTES,
            })
        );
        assert_eq!(validate_pocket_key(&too_long_pocket), Err(over_one));
        assert_ne!(over_one.to_string(), "");
    }

    fn key_alphabet_char() -> impl proptest::strategy::Strategy<Value = char> {
        proptest::sample::select(vec![
            'a',
            'x',
            '0',
            '-',
            '_',
            '.',
            '/',
            '\0',
            '\r',
            '\n',
            ' ',
            '\u{00e9}',
            '\u{4e2d}',
            '\u{1f600}',
        ])
    }

    fn valid_segment_strategy() -> impl proptest::strategy::Strategy<Value = String> {
        use proptest::prelude::*;
        let safe_char = proptest::sample::select(vec![
            'a',
            'b',
            'x',
            '0',
            '-',
            '_',
            '.',
            ' ',
            '\u{00e9}',
            '\u{4e2d}',
            '\u{1f600}',
        ]);
        proptest::collection::vec(safe_char, 1..=16)
            .prop_map(|chars| chars.into_iter().collect::<String>())
            .prop_map(|seg| {
                if seg == "." || seg == ".." {
                    format!("{seg}a")
                } else {
                    seg
                }
            })
    }

    fn near_cap_pair_strategy() -> impl proptest::strategy::Strategy<Value = (String, String)> {
        use proptest::prelude::*;
        let units = proptest::sample::select(vec![
            "a",
            "b/",
            "x",
            ".h",
            "\u{00e9}",
            "\u{4e2d}",
            "\u{1f600}",
        ]);
        let key_units =
            proptest::sample::select(vec!["a", "x", ".k", "\u{00e9}", "\u{4e2d}", "\u{1f600}"]);
        (
            proptest::collection::vec(units, 250..=520),
            proptest::collection::vec(key_units, 1..=12),
            0usize..=140,
        )
            .prop_map(|(pocket_parts, key_parts, trim)| {
                let raw_pocket: String = pocket_parts.concat();
                let target = MAX_RECORD_NAME_BYTES
                    .saturating_sub(trim)
                    .min(raw_pocket.len());
                let cut = raw_pocket.floor_char_boundary(target);
                let pocket = raw_pocket
                    .get(..cut)
                    .unwrap_or("")
                    .trim_end_matches('/')
                    .to_owned();
                (pocket, key_parts.concat())
            })
    }

    fn record_name_pair_strategy() -> impl proptest::strategy::Strategy<Value = (String, String)> {
        use proptest::prelude::*;
        let arbitrary = (
            proptest::collection::vec(key_alphabet_char(), 0..=40)
                .prop_map(|chars| chars.into_iter().collect::<String>()),
            proptest::collection::vec(key_alphabet_char(), 0..=20)
                .prop_map(|chars| chars.into_iter().collect::<String>()),
        );
        let structured = (
            proptest::collection::vec(valid_segment_strategy(), 1..=8)
                .prop_map(|segs| segs.join("/")),
            valid_segment_strategy(),
        );
        prop_oneof![1 => arbitrary, 2 => structured, 2 => near_cap_pair_strategy()]
    }

    #[derive(Default)]
    struct NamePropertyCounts {
        valid: std::cell::Cell<usize>,
        long_valid: std::cell::Cell<usize>,
        multibyte_valid: std::cell::Cell<usize>,
        invalid: std::cell::Cell<usize>,
    }

    fn check_valid_with_x(p: &str, k: &str, counts: &NamePropertyCounts) {
        if validate_record_name(p, k).is_err() {
            counts.invalid.set(counts.invalid.get() + 1);
            return;
        }
        counts.valid.set(counts.valid.get() + 1);
        counts
            .long_valid
            .set(counts.long_valid.get() + usize::from(p.len() + 1 + k.len() >= 900));
        counts
            .multibyte_valid
            .set(counts.multibyte_valid.get() + usize::from(!p.is_ascii() || !k.is_ascii()));
        assert_eq!(validate_record_name(p, "x"), Ok(()), "({p:?}, {k:?})");
        assert_eq!(validate_pocket_key(p), Ok(()), "({p:?}, {k:?})");
    }

    /// Property test for the assumption `PocketKeyValid` rests on in the
    /// specification and Quint model: whenever `(p, k)` is a valid record name,
    /// `(p, "x")` (and thus `validate_pocket_key(p)`) is also valid, including
    /// for long near-1,024-byte and multi-byte UTF-8 keys.
    #[test]
    fn valid_record_name_implies_valid_with_x_property() {
        use proptest::test_runner::{Config as RunnerConfig, RngAlgorithm, TestRng, TestRunner};
        let mut runner = TestRunner::new_with_rng(
            RunnerConfig {
                cases: 600,
                failure_persistence: None,
                ..RunnerConfig::default()
            },
            TestRng::deterministic_rng(RngAlgorithm::ChaCha),
        );
        let counts = NamePropertyCounts::default();
        runner
            .run(&record_name_pair_strategy(), |(p, k)| {
                check_valid_with_x(&p, &k, &counts);
                Ok(())
            })
            .unwrap();
        assert!(
            counts.valid.get() >= 100,
            "too few valid: {}",
            counts.valid.get()
        );
        assert!(
            counts.long_valid.get() >= 20,
            "too few long valid: {}",
            counts.long_valid.get()
        );
        assert!(
            counts.multibyte_valid.get() >= 50,
            "too few multi-byte valid: {}",
            counts.multibyte_valid.get()
        );
        assert!(
            counts.invalid.get() >= 50,
            "too few invalid: {}",
            counts.invalid.get()
        );
    }

    #[test]
    fn ranks_order_by_value() {
        assert!(Rank::new(i64::MIN) < Rank::new(i64::MAX));
        assert_eq!(Rank::new(5).to_string(), "5");
    }

    #[test]
    fn payloads_hold_bytes() {
        assert_eq!(Payload::from(vec![3]).into_bytes(), [3]);
        assert_eq!(Payload::default().as_ref(), b"");
    }

    #[test]
    fn a_held_record_keeps_its_parts() {
        let ctx = crate::trace_context::TraceContext::new("tp", Some(String::from("k=v"))).unwrap();
        let version = super::Version::new(Rank::new(2), Payload::from(vec![1]), Some(ctx.clone()));
        let held = HeldRecord::new(RecordKey::new("k"), version);
        assert_eq!(
            (
                held.key.as_str(),
                held.version.rank,
                held.version.payload.as_ref(),
                held.version.trace_context.as_ref(),
            ),
            ("k", Rank::new(2), [1].as_slice(), Some(&ctx))
        );
    }

    #[test]
    fn a_marked_record_keeps_its_parts() {
        let ctx = crate::trace_context::TraceContext::new("tp", None).unwrap();
        let version = super::Version::new(Rank::new(2), Payload::from(vec![1]), Some(ctx.clone()));
        let marked = MarkedRecord::new(RecordKey::new("k"), version, Mark::Nacked);
        assert_eq!(
            (
                marked.key.as_str(),
                marked.version.rank,
                marked.version.payload.as_ref(),
                marked.version.trace_context.as_ref(),
                marked.mark
            ),
            ("k", Rank::new(2), [1].as_slice(), Some(&ctx), Mark::Nacked)
        );
    }

    #[test]
    fn display_and_parse_round_trip_the_edges() {
        for bits in [
            0,
            1,
            u128::from(u64::MAX),
            u128::from(u64::MAX) + 1,
            0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f,
            u128::MAX,
        ] {
            let id = LeaseId::from_u128(bits);
            let text = id.to_string();
            assert_eq!(text.len(), 36, "{text}");
            assert_eq!(text.parse(), Ok(id), "{text}");
        }
        assert_eq!(
            LeaseId::from_u128(0x017f_22e2_79b0_7cc3_98c4_dc0c_0c07_398f).to_string(),
            "017f22e2-79b0-7cc3-98c4-dc0c0c07398f"
        );
        assert_eq!(
            LeaseId::from_u128(u128::MAX).to_string(),
            "ffffffff-ffff-ffff-ffff-ffffffffffff"
        );
        let non_v7 = "01234567-89ab-4def-8123-456789abcdef";
        assert_eq!(
            non_v7.parse::<LeaseId>(),
            Ok(LeaseId::from_u128(
                0x0123_4567_89ab_4def_8123_4567_89ab_cdef
            )),
            "a well-formed UUID whose version is not 7 parses"
        );
    }

    #[test]
    fn parsing_refuses_every_other_form() {
        let valid = "017f22e2-79b0-7cc3-98c4-dc0c0c07398f";
        let upper = valid.to_uppercase();
        let mixed = "017f22e2-79b0-7CC3-98c4-dc0c0c07398f";
        let unhyphenated = "017f22e279b07cc398c4dc0c0c07398f";
        let misplaced = "017f22e-279b0-7cc3-98c4-dc0c0c07398f";
        let short_35 = "017f22e2-79b0-7cc3-98c4-dc0c0c07398";
        let long_37 = "017f22e2-79b0-7cc3-98c4-dc0c0c07398f0";
        let not_hex = "017f22e2-79b0-7cc3-98c4-dc0c0c07398g";
        let plus = "+17f22e2-79b0-7cc3-98c4-dc0c0c07398f";
        for bad in [
            "",
            "1",
            &upper,
            mixed,
            unhyphenated,
            misplaced,
            short_35,
            long_37,
            not_hex,
            plus,
        ] {
            assert_eq!(
                bad.parse::<LeaseId>(),
                Err(ParseLeaseIdError::Malformed),
                "{bad:?}"
            );
        }
        assert_eq!(
            ParseLeaseIdError::Malformed.to_string(),
            "a lease id is a 36-character hyphenated lower-case UUID (8-4-4-4-12)"
        );
    }

    #[test]
    fn is_uuid_v7_checks_both_version_and_variant() {
        let valid: LeaseId = "017f22e2-79b0-7cc3-98c4-dc0c0c07398f".parse().unwrap();
        assert!(valid.is_uuid_v7());
        assert!(!LeaseId::from_u128(0).is_uuid_v7());
        // Wrong version (4) with RFC 9562 variant 0b10
        let v4: LeaseId = "01234567-89ab-4def-8123-456789abcdef".parse().unwrap();
        assert!(!v4.is_uuid_v7());
        // Version 7 with every other variant (0b00, 0b01, 0b11)
        for var in [0u128, 1, 3] {
            let bits = (1_000u128 << 80) | (7u128 << 76) | (var << 62);
            assert!(!LeaseId::from_u128(bits).is_uuid_v7(), "var={var}");
        }
    }
}
