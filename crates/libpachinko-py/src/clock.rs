//! The Python `FakeClock`, and the times that Python sees.

use std::time::Duration;

use libpachinko::{Clock, FakeClock, Timestamp, earliest_timestamp};
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::prelude::*;
use pyo3::types::{PyDateTime, PyTzInfo, PyTzInfoAccess};

/// How long after 1970 the last `datetime` is, in the year 9999.
const LAST: Duration = Duration::new(253_402_300_799, 999_999_000);

/// A clock that stands at 1970-01-01 00:00 UTC until you move it.
///
/// It counts whole milliseconds. Each call drops its part of one, so two steps of 500 microseconds
/// move nothing. Several boards can share one clock. It cannot be copied or pickled.
#[pyclass(name = "FakeClock", module = "libpachinko", subclass, frozen)]
pub(crate) struct PyFakeClock {
    /// Each board has a clone of this, so no code of a Python subclass runs when it reads the time.
    pub(crate) clock: FakeClock,
}

#[pymethods]
impl PyFakeClock {
    #[new]
    fn new() -> Self {
        let clock = FakeClock::new();
        Self { clock }
    }

    /// Return the time in UTC. One after the year 9999 reads as `datetime.max`.
    fn now<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyAny>> {
        as_datetime(py, self.clock.now())
    }

    /// Move the clock forward, as far as its largest time. A negative step is a `ValueError`.
    fn advance(&self, by: Duration) {
        self.clock.advance(by);
    }

    /// Move the clock to `moment`, forward or back.
    ///
    /// Any time zone will do, but a `datetime` without one is a `TypeError`. An instant before 1970
    /// in UTC is a `ValueError`.
    fn set(&self, moment: &Bound<'_, PyDateTime>) -> PyResult<()> {
        let no_time_zone = || PyTypeError::new_err("moment must have a time zone");
        moment.get_tzinfo().ok_or_else(no_time_zone)?;
        let since_first = moment.sub(first(moment.py())?)?.extract();
        // A negative length of time is the one that does not fit.
        let since_first = since_first
            .map_err(|_| PyValueError::new_err("moment must not be before 1970-01-01 00:00 UTC"))?;
        self.clock
            .set(earliest_timestamp().saturating_add(since_first));
        Ok(())
    }
}

/// Returns a time as a `datetime` in UTC, or the last one that there is.
pub(crate) fn as_datetime(py: Python<'_>, time: Timestamp) -> PyResult<Bound<'_, PyAny>> {
    let since_first = Duration::from_millis(time.as_unix_millis());
    first(py)?.add(since_first.min(LAST))
}

fn first(py: Python<'_>) -> PyResult<Bound<'_, PyDateTime>> {
    let utc = PyTzInfo::utc(py)?;
    PyDateTime::new(py, 1970, 1, 1, 0, 0, 0, 0, Some(&utc))
}
