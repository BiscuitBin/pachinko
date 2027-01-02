//! The native halves of the Python `Board` and `FakeClock`.
//!
//! Times and lengths of time cross as whole milliseconds, and the Python half turns them into its
//! own types. Nothing here holds a Python object.

use std::time::Duration;

use libpachinko::{
    Board, Clock, Config, Discard, FakeClock, Payload, PublishOutcome, Refusal, ShedReason,
    Timestamp, TraceContext,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyInt, PyString};

use crate::pocket::{UNKNOWN, nearest, refusal, signed_64_bit};

/// The `traceparent` and the `tracestate`.
type TraceRow = (String, Option<String>);

/// Both keys, the rank, the payload in its two parts, the reason, `shed_at` and `expires_at`.
type DiscardRow = (
    String,
    String,
    i64,
    Vec<u8>,
    Option<TraceRow>,
    &'static str,
    u64,
    u64,
);

#[pyclass(name = "_NativeFakeClock")]
pub(crate) struct NativeFakeClock {
    clock: FakeClock,
}

#[pymethods]
impl NativeFakeClock {
    #[new]
    fn new() -> Self {
        let clock = FakeClock::new();
        Self { clock }
    }

    fn now(&self) -> u64 {
        self.clock.now().as_unix_millis()
    }

    fn advance(&self, millis: u64) {
        self.clock.advance(Duration::from_millis(millis));
    }

    fn set(&self, millis: u64) {
        self.clock.set(Timestamp::from_unix_millis(millis));
    }
}

#[pyclass(name = "_NativeBoard")]
pub(crate) struct NativeBoard {
    board: Board<FakeClock>,
}

// PyO3 checks the type of every argument before the body of a call runs.
#[pymethods]
impl NativeBoard {
    /// Takes the expiry limit and the pull limit, and then the TTLs of leases, discards and dead
    /// letters. `None` stands for the default.
    #[staticmethod]
    fn start(
        clock: &NativeFakeClock,
        limits: (Option<Bound<'_, PyInt>>, Option<Bound<'_, PyInt>>),
        ttls: [Option<u64>; 3],
    ) -> PyResult<Self> {
        let mut config = Config::default();
        let (expiries, batch) = limits;
        set(&mut config.max_consecutive_expiries, limit(expiries)?);
        set(&mut config.max_pull_batch, limit(batch)?);
        let [lease, discard, dead_letter] = ttls.map(|ttl| ttl.map(Duration::from_millis));
        set(&mut config.lease_ttl, lease);
        set(&mut config.discard_ttl, discard);
        set(&mut config.dead_letter_ttl, dead_letter);
        // The Python half has checked every bound, because its exception carries them.
        let board = Board::start(config, clock.clock.clone());
        let board = board.map_err(|error| PyValueError::new_err(error.to_string()))?;
        Ok(Self { board })
    }

    /// Takes the pocket key and the record key, the rank, and the payload in its two parts. Returns
    /// the outcome.
    // Everything that can fail in Python comes before the one call on the board.
    fn publish(
        &mut self,
        name: (Bound<'_, PyString>, Bound<'_, PyString>),
        rank: &Bound<'_, PyInt>,
        payload: (Bound<'_, PyBytes>, Option<TraceRow>),
    ) -> PyResult<&'static str> {
        let rank = signed_64_bit(rank, "RankOutOfRange")?;
        let (pocket_key, record_key) = name;
        let pocket_key = utf_8(&pocket_key, "the pocket key has no UTF-8 form")?;
        let record_key = utf_8(&record_key, "the record key has no UTF-8 form")?;
        let (bytes, trace) = payload;
        let trace_context = trace.map(|(parent, state)| TraceContext::new(parent, state));
        let payload = Payload::new(bytes.as_bytes().to_vec(), trace_context);
        let published = self.board.publish(pocket_key, record_key, rank, payload);
        published.map(outcome_value).map_err(refused)
    }

    #[getter]
    const fn latest(&self) -> u64 {
        self.board.latest().as_unix_millis()
    }

    #[getter]
    fn discards(&self) -> Vec<DiscardRow> {
        self.board.discards().map(discard_row).collect()
    }
}

fn set<T>(field: &mut T, value: Option<T>) {
    if let Some(value) = value {
        *field = value;
    }
}

fn limit(limit: Option<Bound<'_, PyInt>>) -> PyResult<Option<i64>> {
    limit.map(|limit| nearest(&limit)).transpose()
}

/// Reads a key. One with no UTF-8 form names no record.
fn utf_8<'a>(key: &'a Bound<'_, PyString>, text: &str) -> PyResult<&'a str> {
    key.to_str().map_err(|_| refusal("InvalidRecordName", text))
}

/// The public exception for a refusal of the board.
fn refused(reason: Refusal) -> PyErr {
    let exception = match reason {
        Refusal::InvalidRecordName(_) => "InvalidRecordName",
        Refusal::EqualRank => "EqualRank",
        _ => "Refusal",
    };
    refusal(exception, &reason.to_string())
}

const fn outcome_value(outcome: PublishOutcome) -> &'static str {
    match outcome {
        PublishOutcome::Created => "created",
        PublishOutcome::NewKey => "new_key",
        PublishOutcome::Superseded => "superseded",
        PublishOutcome::Stale => "stale",
        _ => UNKNOWN,
    }
}

fn discard_row(discard: &Discard) -> DiscardRow {
    let discard = discard.clone();
    let trace = discard.payload.trace_context;
    let reason = match discard.reason {
        ShedReason::Superseded => "superseded",
        ShedReason::Stale => "stale",
        // A discard was never nacked.
        _ => UNKNOWN,
    };
    (
        discard.pocket_key,
        discard.key,
        discard.rank,
        discard.payload.bytes,
        trace.map(|trace| (trace.traceparent, trace.tracestate)),
        reason,
        discard.shed_at.as_unix_millis(),
        discard.expires_at.as_unix_millis(),
    )
}
