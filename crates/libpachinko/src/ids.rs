//! The specification's names and values: the id a consumer sends, which pocket and
//! key a record has, its rank and payload, a held record as a batch carries it and,
//! with its mark, as the lease read shows it, and the id of a lease, the fencing
//! token every ack, nack, renew and release carries back, with the one text form
//! the wire carries it in.

use std::fmt;
use std::str::FromStr;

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
    PocketKey,
    "tenant-a"
);
name!(
    /// A record's key, unique in its pocket (`OneRecordPerKeyPerPocket`).
    RecordKey,
    "k1"
);

/// The publisher-supplied order between the versions of one key; higher wins. It
/// orders like the `i64` it holds, negatives and zero included.
///
/// ```
/// use libpachinko::Rank;
/// assert!(Rank::new(2) > Rank::new(1));
/// assert!(Rank::new(-1) < Rank::new(0));
/// assert_eq!(Rank::new(-3).get(), -3);
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
#[non_exhaustive]
pub struct Rank(i64);

impl Rank {
    /// The rank with the given value.
    ///
    /// ```
    /// use libpachinko::Rank;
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

/// Opaque trace context carried beside one version of a record (T69 spike: pure
/// value data; `libpachinko` neither parses trace headers nor emits telemetry).
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct TraceContext {
    /// The caller's `traceparent` value.
    pub traceparent: String,
    /// The optional `tracestate` value carried alongside `traceparent`.
    pub tracestate: Option<String>,
}

impl TraceContext {
    /// An opaque trace context with these parts.
    #[must_use]
    pub const fn new(traceparent: String, tracestate: Option<String>) -> Self {
        Self {
            traceparent,
            tracestate,
        }
    }
}

/// A held record as a pull's batch carries it: the key, the held rank and the held
/// payload. The lease read shows it with its mark, as a [`MarkedRecord`].
///
/// ```
/// use libpachinko::{HeldRecord, Payload, Rank, RecordKey};
///
/// let held = HeldRecord::new(RecordKey::new("k"), Rank::new(2), Payload::default());
/// assert_eq!(held.key.as_str(), "k");
/// assert_eq!(held.rank, Rank::new(2));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct HeldRecord {
    /// The record key.
    pub key: RecordKey,
    /// The rank of the version handed out.
    pub rank: Rank,
    /// The payload of the version handed out.
    pub payload: Payload,
    /// The opaque trace context of the version handed out, if any.
    pub trace_context: Option<TraceContext>,
}

impl HeldRecord {
    /// A held record with these parts.
    ///
    /// ```
    /// use libpachinko::{HeldRecord, Payload, Rank, RecordKey};
    ///
    /// assert_eq!(HeldRecord::new(RecordKey::new("k"), Rank::new(7), Payload::default()).rank.get(), 7);
    /// ```
    #[must_use]
    pub const fn new(key: RecordKey, rank: Rank, payload: Payload) -> Self {
        Self {
            key,
            rank,
            payload,
            trace_context: None,
        }
    }

    /// A held record with these parts and an optional opaque trace context.
    #[must_use]
    pub const fn new_with_trace(
        key: RecordKey,
        rank: Rank,
        payload: Payload,
        trace_context: Option<TraceContext>,
    ) -> Self {
        Self {
            key,
            rank,
            payload,
            trace_context,
        }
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

/// A held record as the lease read shows it: the key, the held rank, the held
/// payload and the record's [`Mark`].
///
/// ```
/// use libpachinko::{Mark, MarkedRecord, Payload, Rank, RecordKey};
///
/// let marked = MarkedRecord::new(RecordKey::new("k"), Rank::new(2), Payload::default(), Mark::Acked);
/// assert_eq!(marked.key.as_str(), "k");
/// assert_eq!(marked.mark, Mark::Acked);
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct MarkedRecord {
    /// The record key.
    pub key: RecordKey,
    /// The rank of the version handed out.
    pub rank: Rank,
    /// The payload of the version handed out.
    pub payload: Payload,
    /// What the consumer has said of it.
    pub mark: Mark,
    /// The opaque trace context of the version handed out, if any.
    pub trace_context: Option<TraceContext>,
}

impl MarkedRecord {
    /// A marked record with these parts.
    ///
    /// ```
    /// use libpachinko::{Mark, MarkedRecord, Payload, Rank, RecordKey};
    ///
    /// let marked = MarkedRecord::new(RecordKey::new("k"), Rank::new(7), Payload::default(), Mark::Unsettled);
    /// assert_eq!((marked.rank.get(), marked.mark), (7, Mark::Unsettled));
    /// ```
    #[must_use]
    pub const fn new(key: RecordKey, rank: Rank, payload: Payload, mark: Mark) -> Self {
        Self {
            key,
            rank,
            payload,
            mark,
            trace_context: None,
        }
    }

    /// A marked record with these parts and an optional opaque trace context.
    #[must_use]
    pub const fn new_with_trace(
        key: RecordKey,
        rank: Rank,
        payload: Payload,
        mark: Mark,
        trace_context: Option<TraceContext>,
    ) -> Self {
        Self {
            key,
            rank,
            payload,
            mark,
            trace_context,
        }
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
        ConsumerId, HeldRecord, LeaseId, Mark, MarkedRecord, ParseLeaseIdError, Payload, PocketKey,
        Rank, RecordKey,
    };

    #[test]
    fn names_convert_from_text_and_display_as_it() {
        assert_eq!(ConsumerId::from(String::from("c")).as_str(), "c");
        assert_eq!(ConsumerId::new("c").to_string(), "c");
        assert!(PocketKey::from("a") < PocketKey::from("b"));
        assert_eq!(RecordKey::new(String::from("k")), RecordKey::from("k"));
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
        let held = HeldRecord::new(RecordKey::new("k"), Rank::new(2), Payload::from(vec![1]));
        assert_eq!(
            (held.key.as_str(), held.rank, held.payload.as_ref()),
            ("k", Rank::new(2), [1].as_slice())
        );
    }

    #[test]
    fn a_marked_record_keeps_its_parts() {
        let marked = MarkedRecord::new(
            RecordKey::new("k"),
            Rank::new(2),
            Payload::from(vec![1]),
            Mark::Nacked,
        );
        assert_eq!(
            (
                marked.key.as_str(),
                marked.rank,
                marked.payload.as_ref(),
                marked.mark
            ),
            ("k", Rank::new(2), [1].as_slice(), Mark::Nacked)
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
