//! The native half of the Python `Board`.
//!
//! It makes one call on the Rust board for each call of `Board`, and holds no Python object. An
//! enum crosses as the value of its Python member.

use std::time::Duration;

use libpachinko::{
    Board, Config, Discard, FakeClock, Payload, PublishOutcome, Refusal, ShedReason, TraceContext,
};
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyInt, PyString};

use crate::clock::{PyFakeClock, as_datetime};
use crate::pocket::{UNKNOWN, refusal, signed_64_bit};

/// A `traceparent` and a `tracestate`.
type TraceRow<T> = (T, Option<T>);

/// The fields of a Python `Discard`, in their order.
type DiscardRow<'a, 'py> = (
    &'a str,
    &'a str,
    i64,
    &'a [u8],
    Option<TraceRow<&'a str>>,
    &'static str,
    Bound<'py, PyAny>,
    Bound<'py, PyAny>,
);

#[pyclass(name = "_NativeBoard")]
pub(crate) struct NativeBoard {
    board: Board<FakeClock>,
}

// PyO3 checks the type of every argument before the body of a call runs.
#[pymethods]
impl NativeBoard {
    /// Takes the settings in the order of the Python `ConfigBound`. The Python half has checked
    /// their bounds, and `None` stands for a default.
    #[staticmethod]
    fn start(
        clock: &PyFakeClock,
        limits: (Option<Bound<'_, PyInt>>, Option<Bound<'_, PyInt>>),
        ttls: (Option<Duration>, Option<Duration>, Option<Duration>),
    ) -> PyResult<Self> {
        // A limit is at least 1 by now, so one that does not fit is too big.
        let limit = |limit: Bound<'_, PyInt>| limit.extract().unwrap_or(i64::MAX);
        let mut config = Config::default();
        config.max_consecutive_expiries = limits.0.map_or(config.max_consecutive_expiries, limit);
        config.max_pull_batch = limits.1.map_or(config.max_pull_batch, limit);
        config.lease_ttl = ttls.0.unwrap_or(config.lease_ttl);
        config.discard_ttl = ttls.1.unwrap_or(config.discard_ttl);
        config.dead_letter_ttl = ttls.2.unwrap_or(config.dead_letter_ttl);
        let board = Board::start(config, clock.clock.clone());
        let board = board.map_err(|error| refusal("Refusal", &error.to_string()))?;
        Ok(Self { board })
    }

    /// Returns the outcome. Everything that can fail in Python comes before the call on the board.
    fn publish(
        &mut self,
        pocket_key: &Bound<'_, PyString>,
        record_key: &Bound<'_, PyString>,
        rank: &Bound<'_, PyInt>,
        payload: (Bound<'_, PyBytes>, Option<TraceRow<String>>),
    ) -> PyResult<&'static str> {
        let rank = signed_64_bit(rank, "RankOutOfRange")?;
        let no_utf_8 = |text| move |_| refusal("InvalidRecordName", text);
        let pocket_key = pocket_key
            .to_str()
            .map_err(no_utf_8("the pocket key has no UTF-8 form"))?;
        let record_key = record_key
            .to_str()
            .map_err(no_utf_8("the record key has no UTF-8 form"))?;
        let (bytes, trace) = payload;
        let trace_context = trace.map(|(parent, state)| TraceContext::new(parent, state));
        let payload = Payload::new(bytes.as_bytes().to_vec(), trace_context);
        let published = self.board.publish(pocket_key, record_key, rank, payload);
        published.map(outcome_value).map_err(refused)
    }

    #[getter]
    fn latest<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        as_datetime(py, self.board.latest())
    }

    #[getter]
    fn discards<'a, 'py>(&'a self, py: Python<'py>) -> PyResult<Vec<DiscardRow<'a, 'py>>> {
        let discards = self.board.discards();
        discards.map(|discard| discard_row(py, discard)).collect()
    }
}

/// The public exception for a refusal of the Rust board.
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

fn discard_row<'a, 'py>(py: Python<'py>, discard: &'a Discard) -> PyResult<DiscardRow<'a, 'py>> {
    let trace = discard.payload.trace_context.as_ref();
    let reason = match discard.reason {
        ShedReason::Superseded => "superseded",
        ShedReason::Stale => "stale",
        _ => UNKNOWN,
    };
    Ok((
        &discard.pocket_key,
        &discard.key,
        discard.rank,
        &discard.payload.bytes,
        trace.map(|trace| (trace.traceparent.as_str(), trace.tracestate.as_deref())),
        reason,
        as_datetime(py, discard.shed_at)?,
        as_datetime(py, discard.expires_at)?,
    ))
}
