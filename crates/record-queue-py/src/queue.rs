//! The native half of `record_queue.RecordQueue`.
//!
//! Outcomes and shed reasons cross to Python as string tags, and a refusal as a
//! [`_NativeRefusal`] that carries one. The Python package turns each tag into its public type.

use pyo3::exceptions::{PyException, PyOverflowError, PyRuntimeError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use record_queue::{PublishOutcome, RecordQueue, Refusal, ShedReason, ShedVersion};

pyo3::create_exception!(
    _native,
    _NativeRefusal,
    PyException,
    "A refused call. Its one argument is the refusal's tag."
);

/// A Python object the queue stores. `Py` is not `Clone`, because a clone needs the interpreter.
struct PyObj(Py<PyAny>);

impl Clone for PyObj {
    fn clone(&self) -> Self {
        Python::attach(|py| Self(self.0.clone_ref(py)))
    }
}

/// The key, rank, payload, reason tag and note of a shed version.
type ShedRow = (String, i64, Py<PyAny>, &'static str, Option<Py<PyAny>>);

#[pyclass(name = "_NativeQueue")]
#[derive(Default)]
pub(crate) struct NativeQueue {
    queue: RecordQueue<PyObj, PyObj>,
    /// The arrival of the next accepted publish.
    next_arrival: i64,
}

#[pymethods]
impl NativeQueue {
    #[new]
    fn new() -> Self {
        Self::default()
    }

    // `key` is converted before the body runs, so a broken key is refused before `rank` is read.
    fn publish(
        &mut self,
        key: String,
        rank: &Bound<'_, PyAny>,
        payload: Py<PyAny>,
    ) -> PyResult<(&'static str, Option<ShedRow>)> {
        let rank = rank_from_python(rank)?;
        let result = self
            .queue
            .publish(key, rank, self.next_arrival, PyObj(payload))
            .map_err(refusal_to_python)?;
        self.next_arrival += 1;
        let shed = result.shed.map(shed_to_python).transpose()?;
        Ok((outcome_tag(result.outcome)?, shed))
    }

    fn __len__(&self) -> usize {
        self.queue.len()
    }

    fn __contains__(&self, key: &Bound<'_, PyAny>) -> bool {
        key.extract::<&str>()
            .is_ok_and(|key| self.queue.contains_key(key))
    }

    // Python forbids attaching here, so this must not clone a payload.
    #[expect(
        clippy::same_name_method,
        reason = "`#[pymethods]` puts a trait method of this name beside it"
    )]
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        self.queue
            .payloads()
            .try_for_each(|payload| visit.call(&payload.0))
    }

    fn __clear__(&mut self) {
        self.queue = RecordQueue::new();
    }
}

fn rank_from_python(rank: &Bound<'_, PyAny>) -> PyResult<i64> {
    rank.extract().map_err(|error: PyErr| {
        if error.is_instance_of::<PyOverflowError>(rank.py()) {
            _NativeRefusal::new_err("rank_out_of_range")
        } else {
            error
        }
    })
}

fn refusal_to_python(refusal: Refusal) -> PyErr {
    match refusal {
        Refusal::EqualRank => _NativeRefusal::new_err("equal_rank"),
        _ => PyRuntimeError::new_err(refusal.to_string()),
    }
}

fn outcome_tag(outcome: PublishOutcome) -> PyResult<&'static str> {
    match outcome {
        PublishOutcome::NewKey => Ok("new_key"),
        PublishOutcome::Superseded => Ok("superseded"),
        PublishOutcome::Stale => Ok("stale"),
        _ => Err(PyRuntimeError::new_err("unexpected publish outcome")),
    }
}

fn shed_to_python(shed: ShedVersion<PyObj, PyObj>) -> PyResult<ShedRow> {
    let reason = match shed.reason {
        ShedReason::Superseded => "superseded",
        ShedReason::Stale => "stale",
        _ => return Err(PyRuntimeError::new_err("unexpected shed reason")),
    };
    let note = shed.note.map(|note| note.0);
    Ok((shed.key, shed.rank, shed.payload.0, reason, note))
}

#[cfg(test)]
mod tests {
    use pyo3::exceptions::{PyTypeError, PyUnicodeEncodeError};
    use pyo3::prelude::*;
    use pyo3::types::PyString;

    use super::{NativeQueue, PyObj};

    /// The arrival the next accepted publish takes, and the only stored payload.
    fn state(queue: &Bound<'_, NativeQueue>) -> (i64, String) {
        let py = queue.py();
        let queue = queue.borrow();
        let payloads: Vec<String> = queue
            .queue
            .payloads()
            .map(|payload| payload.0.extract(py).expect("a str payload"))
            .collect();
        assert_eq!(payloads.len(), 1);
        (queue.next_arrival, payloads.concat())
    }

    fn publish<'py>(
        queue: &Bound<'py, NativeQueue>,
        key: &Bound<'py, PyAny>,
        rank: i128,
        payload: &str,
    ) -> PyResult<Bound<'py, PyAny>> {
        queue.call_method1("publish", (key, rank, payload))
    }

    #[test]
    fn every_accepted_publish_spends_an_arrival_and_no_refusal_does() {
        Python::attach(|py| {
            let queue = Bound::new(py, NativeQueue::new()).expect("a queue");
            let key = PyString::new(py, "k1").into_any();
            let broken = py.eval(c"'\\ud800'", None, None).expect("a str");
            let number = 1_i64.into_pyobject(py).expect("an int").into_any();
            let too_high = i128::from(i64::MAX) + 1;

            let new = publish(&queue, &key, 2, "new").expect("a new key");
            assert_eq!(new.to_string(), "('new_key', None)");
            assert_eq!(state(&queue), (1, "new".to_owned()));

            let refused = publish(&queue, &number, 3, "x").expect_err("not a str");
            assert!(refused.is_instance_of::<PyTypeError>(py));
            let refused = publish(&queue, &broken, too_high, "x").expect_err("a lone surrogate");
            assert!(refused.is_instance_of::<PyUnicodeEncodeError>(py));
            let refused = publish(&queue, &key, too_high, "x").expect_err("too high");
            assert_eq!(refused.to_string(), "_NativeRefusal: rank_out_of_range");
            let refused = publish(&queue, &key, 2, "x").expect_err("an equal rank");
            assert_eq!(refused.to_string(), "_NativeRefusal: equal_rank");
            assert_eq!(state(&queue), (1, "new".to_owned()));

            let lower = publish(&queue, &key, 1, "low").expect("a lower rank");
            let row = "('stale', ('k1', 1, 'low', 'stale', None))";
            assert_eq!(lower.to_string(), row);
            assert_eq!(state(&queue), (2, "new".to_owned()));
            let higher = publish(&queue, &key, 3, "high").expect("a higher rank");
            let row = "('superseded', ('k1', 2, 'new', 'superseded', None))";
            assert_eq!(higher.to_string(), row);
            assert_eq!(state(&queue), (3, "high".to_owned()));

            assert_eq!(queue.len().expect("a length"), 1);
            let holds = |key: &Bound<'_, PyAny>| queue.contains(key).expect("an answer");
            assert_eq!([&key, &broken, &number].map(holds), [true, false, false]);
        });
    }

    #[test]
    fn a_cloned_payload_is_the_same_object() {
        Python::attach(|py| {
            let payload = PyObj(
                py.eval(c"object()", None, None)
                    .expect("an object")
                    .unbind(),
            );
            assert!(payload.clone().0.is(&payload.0));
        });
    }
}
