//! What a publisher sends with a rank. The board never reads it.

/// The bytes of a version, and the trace context sent with them.
///
/// ```
/// let payload = libpachinko::Payload::new(b"v1".to_vec(), None);
/// assert_eq!(payload.bytes, b"v1");
/// ```
#[derive(Clone, Debug, PartialEq, Eq)]
#[non_exhaustive]
pub struct Payload {
    /// The bytes.
    pub bytes: Vec<u8>,
    /// The trace context, if one was sent. A version never takes that of another.
    pub trace_context: Option<TraceContext>,
}

impl Payload {
    /// Makes a payload.
    ///
    /// ```
    /// use libpachinko::{Payload, TraceContext};
    ///
    /// let trace_context = TraceContext::new("00-1-2-01".to_owned(), None);
    /// let payload = Payload::new(Vec::new(), Some(trace_context.clone()));
    /// assert_eq!(payload.trace_context, Some(trace_context));
    /// ```
    #[must_use]
    pub const fn new(bytes: Vec<u8>, trace_context: Option<TraceContext>) -> Self {
        Self {
            bytes,
            trace_context,
        }
    }
}

/// A trace context, carried as it came. Nothing checks it.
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
    /// use libpachinko::TraceContext;
    ///
    /// let trace_context = TraceContext::new("a".to_owned(), Some("b=c".to_owned()));
    /// assert_eq!(trace_context.tracestate.as_deref(), Some("b=c"));
    /// ```
    #[must_use]
    pub const fn new(traceparent: String, tracestate: Option<String>) -> Self {
        Self {
            traceparent,
            tracestate,
        }
    }
}
