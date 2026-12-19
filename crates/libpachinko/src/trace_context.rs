//! Caller-supplied per-version distributed trace context (decision 0033).
//!
//! Pachinko treats trace propagation as a transport: a [`TraceContext`] holds
//! an opaque `traceparent` and an optional opaque `tracestate` verbatim without
//! parsing W3C syntax, checking only decoded UTF-8 byte lengths and safe ASCII
//! byte ranges.

/// Maximum decoded UTF-8 byte length of [`TraceContext::traceparent`]
/// (decision 0033).
///
/// ```
/// assert_eq!(libpachinko::MAX_TRACEPARENT_BYTES, 128);
/// ```
pub const MAX_TRACEPARENT_BYTES: usize = 128;

/// Maximum decoded UTF-8 byte length of [`TraceContext::tracestate`]
/// (decision 0033).
///
/// ```
/// assert_eq!(libpachinko::MAX_TRACESTATE_BYTES, 512);
/// ```
pub const MAX_TRACESTATE_BYTES: usize = 512;

/// Why [`TraceContext::new`] refused a `traceparent` or `tracestate` value
/// (decision 0033).
///
/// Validation checks `traceparent` first (non-empty, then length, then bytes)
/// and then `tracestate` when present (length, then bytes). Error messages
/// never echo untrusted input.
///
/// ```
/// use libpachinko::{TraceContext, TraceContextError};
///
/// assert_eq!(TraceContext::new("", None), Err(TraceContextError::EmptyTraceparent));
/// assert_eq!(
///     TraceContext::new("a\tb", None),
///     Err(TraceContextError::InvalidTraceparentChar)
/// );
/// ```
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, thiserror::Error)]
#[non_exhaustive]
pub enum TraceContextError {
    /// `traceparent` is empty.
    ///
    /// ```
    /// use libpachinko::{TraceContext, TraceContextError};
    ///
    /// let error = TraceContext::new("", None).unwrap_err();
    /// assert_eq!(error, TraceContextError::EmptyTraceparent);
    /// assert_eq!(error.to_string(), "trace_context.traceparent must not be empty");
    /// ```
    #[error("trace_context.traceparent must not be empty")]
    EmptyTraceparent,
    /// `traceparent` exceeds [`MAX_TRACEPARENT_BYTES`] decoded bytes.
    ///
    /// ```
    /// use libpachinko::{MAX_TRACEPARENT_BYTES, TraceContext, TraceContextError};
    ///
    /// let error = TraceContext::new("a".repeat(MAX_TRACEPARENT_BYTES + 1), None).unwrap_err();
    /// assert_eq!(
    ///     error,
    ///     TraceContextError::TraceparentTooLong {
    ///         bytes: MAX_TRACEPARENT_BYTES + 1,
    ///         max: MAX_TRACEPARENT_BYTES,
    ///     }
    /// );
    /// assert_eq!(
    ///     error.to_string(),
    ///     "trace_context.traceparent is 129 bytes, exceeding the 128-byte limit"
    /// );
    /// ```
    #[error("trace_context.traceparent is {bytes} bytes, exceeding the {max}-byte limit")]
    TraceparentTooLong {
        /// The supplied `traceparent` length in decoded UTF-8 bytes.
        ///
        /// ```
        /// use libpachinko::{TraceContext, TraceContextError};
        ///
        /// let error = TraceContext::new("a".repeat(129), None).unwrap_err();
        /// assert!(matches!(
        ///     error,
        ///     TraceContextError::TraceparentTooLong { bytes: 129, .. }
        /// ));
        /// ```
        bytes: usize,
        /// The maximum allowed length ([`MAX_TRACEPARENT_BYTES`]).
        ///
        /// ```
        /// use libpachinko::{TraceContext, TraceContextError};
        ///
        /// let error = TraceContext::new("a".repeat(129), None).unwrap_err();
        /// assert!(matches!(
        ///     error,
        ///     TraceContextError::TraceparentTooLong { max: 128, .. }
        /// ));
        /// ```
        max: usize,
    },
    /// `traceparent` contains a byte outside printable ASCII (`0x20..=0x7E`).
    ///
    /// ```
    /// use libpachinko::{TraceContext, TraceContextError};
    ///
    /// let error = TraceContext::new("a\nb", None).unwrap_err();
    /// assert_eq!(error, TraceContextError::InvalidTraceparentChar);
    /// assert_eq!(
    ///     error.to_string(),
    ///     "trace_context.traceparent must contain only printable ASCII bytes (0x20-0x7E)"
    /// );
    /// ```
    #[error("trace_context.traceparent must contain only printable ASCII bytes (0x20-0x7E)")]
    InvalidTraceparentChar,
    /// `tracestate` exceeds [`MAX_TRACESTATE_BYTES`] decoded bytes.
    ///
    /// ```
    /// use libpachinko::{MAX_TRACESTATE_BYTES, TraceContext, TraceContextError};
    ///
    /// let error = TraceContext::new("ok", Some("b".repeat(MAX_TRACESTATE_BYTES + 1))).unwrap_err();
    /// assert_eq!(
    ///     error,
    ///     TraceContextError::TracestateTooLong {
    ///         bytes: MAX_TRACESTATE_BYTES + 1,
    ///         max: MAX_TRACESTATE_BYTES,
    ///     }
    /// );
    /// assert_eq!(
    ///     error.to_string(),
    ///     "trace_context.tracestate is 513 bytes, exceeding the 512-byte limit"
    /// );
    /// ```
    #[error("trace_context.tracestate is {bytes} bytes, exceeding the {max}-byte limit")]
    TracestateTooLong {
        /// The supplied `tracestate` length in decoded UTF-8 bytes.
        ///
        /// ```
        /// use libpachinko::{TraceContext, TraceContextError};
        ///
        /// let error = TraceContext::new("ok", Some("b".repeat(513))).unwrap_err();
        /// assert!(matches!(
        ///     error,
        ///     TraceContextError::TracestateTooLong { bytes: 513, .. }
        /// ));
        /// ```
        bytes: usize,
        /// The maximum allowed length ([`MAX_TRACESTATE_BYTES`]).
        ///
        /// ```
        /// use libpachinko::{TraceContext, TraceContextError};
        ///
        /// let error = TraceContext::new("ok", Some("b".repeat(513))).unwrap_err();
        /// assert!(matches!(
        ///     error,
        ///     TraceContextError::TracestateTooLong { max: 512, .. }
        /// ));
        /// ```
        max: usize,
    },
    /// `tracestate` contains a byte outside printable ASCII (`0x20..=0x7E`) and
    /// horizontal tab (`0x09`).
    ///
    /// ```
    /// use libpachinko::{TraceContext, TraceContextError};
    ///
    /// let error = TraceContext::new("ok", Some("a\rb".to_owned())).unwrap_err();
    /// assert_eq!(error, TraceContextError::InvalidTracestateChar);
    /// assert_eq!(
    ///     error.to_string(),
    ///     "trace_context.tracestate must contain only printable ASCII bytes (0x20-0x7E) or horizontal tab (0x09)"
    /// );
    /// ```
    #[error(
        "trace_context.tracestate must contain only printable ASCII bytes (0x20-0x7E) or horizontal tab (0x09)"
    )]
    InvalidTracestateChar,
}

/// Caller-supplied trace context carried verbatim with one record version
/// (decision 0033).
///
/// `traceparent` is 1 to [`MAX_TRACEPARENT_BYTES`] decoded bytes of printable
/// ASCII (`0x20..=0x7E`); optional `tracestate` is 0 to
/// [`MAX_TRACESTATE_BYTES`] decoded bytes of printable ASCII (`0x20..=0x7E`) or
/// horizontal tab (`0x09`). W3C syntax is not parsed and accepted values are
/// stored and returned byte for byte.
///
/// ```
/// use libpachinko::TraceContext;
///
/// let ctx = TraceContext::new(
///     "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01",
///     Some(String::from("rojo=00f067aa0ba902b7")),
/// )
/// .unwrap();
/// assert_eq!(
///     ctx.traceparent(),
///     "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
/// );
/// assert_eq!(ctx.tracestate(), Some("rojo=00f067aa0ba902b7"));
/// ```
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
#[non_exhaustive]
pub struct TraceContext {
    traceparent: String,
    tracestate: Option<String>,
}

const fn is_printable_ascii(byte: u8) -> bool {
    matches!(byte, 0x20..=0x7E)
}

fn validate_traceparent(traceparent: &str) -> Result<(), TraceContextError> {
    if traceparent.is_empty() {
        return Err(TraceContextError::EmptyTraceparent);
    }
    let bytes = traceparent.len();
    if bytes > MAX_TRACEPARENT_BYTES {
        return Err(TraceContextError::TraceparentTooLong {
            bytes,
            max: MAX_TRACEPARENT_BYTES,
        });
    }
    if !traceparent.bytes().all(is_printable_ascii) {
        return Err(TraceContextError::InvalidTraceparentChar);
    }
    Ok(())
}

fn validate_tracestate(tracestate: &str) -> Result<(), TraceContextError> {
    let bytes = tracestate.len();
    if bytes > MAX_TRACESTATE_BYTES {
        return Err(TraceContextError::TracestateTooLong {
            bytes,
            max: MAX_TRACESTATE_BYTES,
        });
    }
    if !tracestate
        .bytes()
        .all(|byte| is_printable_ascii(byte) || byte == b'\t')
    {
        return Err(TraceContextError::InvalidTracestateChar);
    }
    Ok(())
}

impl TraceContext {
    /// Builds a validated [`TraceContext`], checking `traceparent` first and
    /// then `tracestate` when `Some`.
    ///
    /// # Errors
    ///
    /// Returns [`TraceContextError::EmptyTraceparent`] when `traceparent` is
    /// empty, [`TraceContextError::TraceparentTooLong`] when `traceparent`
    /// exceeds [`MAX_TRACEPARENT_BYTES`] bytes,
    /// [`TraceContextError::InvalidTraceparentChar`] when `traceparent`
    /// contains any byte outside `0x20..=0x7E`,
    /// [`TraceContextError::TracestateTooLong`] when `tracestate` exceeds
    /// [`MAX_TRACESTATE_BYTES`] bytes, or
    /// [`TraceContextError::InvalidTracestateChar`] when `tracestate` contains
    /// any byte outside `0x20..=0x7E` and `0x09`.
    ///
    /// ```
    /// use libpachinko::{TraceContext, TraceContextError};
    ///
    /// let ctx = TraceContext::new("not-a-w3c-traceparent", Some(String::new())).unwrap();
    /// assert_eq!(ctx.traceparent(), "not-a-w3c-traceparent");
    /// assert_eq!(ctx.tracestate(), Some(""));
    /// assert_eq!(TraceContext::new("", None), Err(TraceContextError::EmptyTraceparent));
    /// ```
    pub fn new(
        traceparent: impl Into<String>,
        tracestate: Option<String>,
    ) -> Result<Self, TraceContextError> {
        let traceparent = traceparent.into();
        validate_traceparent(&traceparent)?;
        if let Some(ref state) = tracestate {
            validate_tracestate(state)?;
        }
        Ok(Self {
            traceparent,
            tracestate,
        })
    }

    /// The `traceparent` string, verbatim as supplied.
    ///
    /// ```
    /// use libpachinko::TraceContext;
    ///
    /// let ctx = TraceContext::new("tp", None).unwrap();
    /// assert_eq!(ctx.traceparent(), "tp");
    /// ```
    #[must_use]
    pub fn traceparent(&self) -> &str {
        &self.traceparent
    }

    /// The optional `tracestate` string, verbatim as supplied.
    ///
    /// ```
    /// use libpachinko::TraceContext;
    ///
    /// assert_eq!(TraceContext::new("tp", None).unwrap().tracestate(), None);
    /// assert_eq!(
    ///     TraceContext::new("tp", Some(String::from("a=1\tb=2"))).unwrap().tracestate(),
    ///     Some("a=1\tb=2")
    /// );
    /// ```
    #[must_use]
    pub fn tracestate(&self) -> Option<&str> {
        self.tracestate.as_deref()
    }

    /// Consumes the trace context and returns `(traceparent, tracestate)`.
    ///
    /// ```
    /// use libpachinko::TraceContext;
    ///
    /// let ctx = TraceContext::new("tp", Some(String::from("k=v"))).unwrap();
    /// assert_eq!(ctx.into_parts(), (String::from("tp"), Some(String::from("k=v"))));
    /// ```
    #[must_use]
    pub fn into_parts(self) -> (String, Option<String>) {
        (self.traceparent, self.tracestate)
    }
}

#[cfg(test)]
mod tests {
    use std::hash::{DefaultHasher, Hash, Hasher};

    use super::{MAX_TRACEPARENT_BYTES, MAX_TRACESTATE_BYTES, TraceContext, TraceContextError};

    fn assert_value_traits<
        T: Clone + std::fmt::Debug + PartialEq + Eq + Hash + Send + Sync + 'static,
    >() {
    }

    fn hash_of<T: Hash>(value: &T) -> u64 {
        let mut hasher = DefaultHasher::new();
        value.hash(&mut hasher);
        hasher.finish()
    }

    #[test]
    fn types_satisfy_invariant_3_and_value_traits() {
        assert_value_traits::<TraceContext>();
        assert_value_traits::<TraceContextError>();
    }

    #[test]
    fn accepts_exact_boundaries_and_verbatim_characters() {
        assert_eq!(MAX_TRACEPARENT_BYTES, 128);
        assert_eq!(MAX_TRACESTATE_BYTES, 512);

        let one = TraceContext::new(" ", Some(String::new())).unwrap();
        assert_eq!((one.traceparent(), one.tracestate()), (" ", Some("")));

        let printable: String = (0x20u8..=0x7Eu8).map(char::from).collect();
        assert_eq!(printable.len(), 95);
        let ctx = TraceContext::new(printable.clone(), Some(format!("\t{printable}"))).unwrap();
        assert_eq!(ctx.traceparent(), printable);
        assert_eq!(ctx.tracestate(), Some(format!("\t{printable}").as_str()));

        let non_w3c =
            TraceContext::new("not-a-w3c-traceparent ", Some("   \t ".to_owned())).unwrap();
        assert_eq!(non_w3c.traceparent(), "not-a-w3c-traceparent ");
        assert_eq!(non_w3c.tracestate(), Some("   \t "));

        let full_parent = "a".repeat(MAX_TRACEPARENT_BYTES);
        let full_state = format!("\t{}", "b".repeat(MAX_TRACESTATE_BYTES - 1));
        let full = TraceContext::new(full_parent.clone(), Some(full_state.clone())).unwrap();
        assert_eq!(hash_of(&full), hash_of(&full.clone()));
        assert_eq!(full.into_parts(), (full_parent, Some(full_state)));
    }

    #[test]
    fn checks_traceparent_before_tracestate_and_rejects_out_of_range_bytes() {
        assert_eq!(
            TraceContext::new("", Some("x".repeat(MAX_TRACESTATE_BYTES + 1))),
            Err(TraceContextError::EmptyTraceparent)
        );
        assert_eq!(
            TraceContext::new("a".repeat(MAX_TRACEPARENT_BYTES + 1), Some("\0".to_owned()),),
            Err(TraceContextError::TraceparentTooLong {
                bytes: MAX_TRACEPARENT_BYTES + 1,
                max: MAX_TRACEPARENT_BYTES,
            })
        );
        assert_eq!(
            TraceContext::new("a\tb", Some("x".repeat(MAX_TRACESTATE_BYTES + 1))),
            Err(TraceContextError::InvalidTraceparentChar)
        );
        for byte in (0x00u8..0x20).chain(0x7Fu8..=0x7Fu8) {
            let s = String::from(char::from(byte));
            assert_eq!(
                TraceContext::new(s.clone(), None),
                Err(TraceContextError::InvalidTraceparentChar),
                "traceparent byte {byte:#04x}"
            );
            if byte == b'\t' {
                assert!(TraceContext::new("ok", Some(s)).is_ok());
            } else {
                assert_eq!(
                    TraceContext::new("ok", Some(s)),
                    Err(TraceContextError::InvalidTracestateChar),
                    "tracestate byte {byte:#04x}"
                );
            }
        }
        assert_eq!(
            TraceContext::new("café", None),
            Err(TraceContextError::InvalidTraceparentChar)
        );
        assert_eq!(
            TraceContext::new("ok", Some("café".to_owned())),
            Err(TraceContextError::InvalidTracestateChar)
        );
        assert_eq!(
            TraceContext::new("ok", Some("a".repeat(MAX_TRACESTATE_BYTES + 1))),
            Err(TraceContextError::TracestateTooLong {
                bytes: MAX_TRACESTATE_BYTES + 1,
                max: MAX_TRACESTATE_BYTES,
            })
        );
    }

    #[test]
    fn error_variants_format_stable_display_messages() {
        assert_eq!(
            TraceContext::new("", None).unwrap_err().to_string(),
            "trace_context.traceparent must not be empty"
        );
        assert_eq!(
            TraceContext::new("a".repeat(129), None)
                .unwrap_err()
                .to_string(),
            "trace_context.traceparent is 129 bytes, exceeding the 128-byte limit"
        );
        assert_eq!(
            TraceContext::new("a\tb", None).unwrap_err().to_string(),
            "trace_context.traceparent must contain only printable ASCII bytes (0x20-0x7E)"
        );
        assert_eq!(
            TraceContext::new("ok", Some("b".repeat(513)))
                .unwrap_err()
                .to_string(),
            "trace_context.tracestate is 513 bytes, exceeding the 512-byte limit"
        );
        assert_eq!(
            TraceContext::new("ok", Some("a\nb".to_owned()))
                .unwrap_err()
                .to_string(),
            "trace_context.tracestate must contain only printable ASCII bytes (0x20-0x7E) or horizontal tab (0x09)"
        );
    }
}
