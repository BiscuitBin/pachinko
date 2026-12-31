//! The native half of `record_queue.RecordQueue`.
//!
//! Outcomes and shed reasons cross to Python as string tags, and a refusal as a
//! [`_NativeRefusal`] that carries one. The Python package turns each tag into its public type.

use pyo3::exceptions::{PyException, PyRuntimeError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use pyo3::types::PyInt;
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
    let rank = rank.cast::<PyInt>()?;
    // An `int` fails to convert only when it does not fit.
    rank.extract()
        .map_err(|_| _NativeRefusal::new_err("rank_out_of_range"))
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
    use pyo3::prelude::*;
    use pyo3::types::PyDict;

    use super::{_NativeRefusal, NativeQueue, PyObj};

    /// The arrival the next accepted publish takes, and the rank and payload stored for `k1`.
    fn state(queue: &Bound<'_, NativeQueue>) -> (i64, Option<(i64, String)>) {
        let py = queue.py();
        let queue = queue.borrow();
        // Superseding `k1` on a clone sheds the stored version.
        let mut clone = queue.queue.clone();
        let result = clone.publish("k1".to_owned(), i64::MAX, 0, PyObj(py.None()));
        let shed = result.expect("a rank below the maximum").shed;
        let payload = |payload: PyObj| payload.0.extract(py).expect("a str payload");
        let stored = shed.map(|shed| (shed.rank, payload(shed.payload)));
        (queue.next_arrival, stored)
    }

    /// The whole text of a native refusal, or the type name of a built-in exception.
    fn refused(answer: PyResult<Bound<'_, PyAny>>, py: Python<'_>) -> String {
        let error = answer.expect_err("a refusal");
        if error.is_instance_of::<_NativeRefusal>(py) {
            error.to_string()
        } else {
            error.get_type(py).name().expect("a name").to_string()
        }
    }

    #[test]
    fn a_refusal_changes_nothing_and_spends_no_arrival() {
        Python::attach(|py| {
            let refusals: Vec<(Bound<'_, PyAny>, Bound<'_, PyAny>, String)> = py
                .eval(
                    c"[
                        (1, 3, 'TypeError'),
                        ('\\ud800', 2**63, 'UnicodeEncodeError'),
                        ('k1', '3', 'TypeError'),
                        ('k1', 2**63, '_NativeRefusal: rank_out_of_range'),
                        ('k1', -2**63 - 1, '_NativeRefusal: rank_out_of_range'),
                    ]",
                    None,
                    None,
                )
                .and_then(|refusals| refusals.extract())
                .expect("a list of refusals");
            let queue = Bound::new(py, NativeQueue::new()).expect("a queue");
            assert_eq!(state(&queue), (0, None));
            for (key, rank, expected) in &refusals {
                let answer = queue.call_method1("publish", (key, rank, "x"));
                assert_eq!(refused(answer, py), *expected);
                assert_eq!(state(&queue), (0, None), "{expected}");
            }
            let stored = (1, Some((2, "new".to_owned())));
            queue
                .call_method1("publish", ("k1", 2, "new"))
                .expect("a new key");
            for (key, rank, expected) in &refusals {
                let answer = queue.call_method1("publish", (key, rank, "x"));
                assert_eq!(refused(answer, py), *expected);
                assert_eq!(state(&queue), stored, "{expected}");
            }
            let equal = queue.call_method1("publish", ("k1", 2, "x"));
            assert_eq!(refused(equal, py), "_NativeRefusal: equal_rank");
            assert_eq!(state(&queue), stored);
        });
    }

    #[test]
    fn an_accepted_publish_spends_an_arrival_and_answers_in_tags() {
        Python::attach(|py| {
            let queue = Bound::new(py, NativeQueue::new()).expect("a queue");
            let steps = [
                (2, "new", "('new_key', None)"),
                (1, "low", "('stale', ('k1', 1, 'low', 'stale', None))"),
                (
                    3,
                    "high",
                    "('superseded', ('k1', 2, 'new', 'superseded', None))",
                ),
            ];
            for ((rank, payload, expected), arrivals) in steps.into_iter().zip(1..) {
                let answer = queue.call_method1("publish", ("k1", rank, payload));
                assert_eq!(answer.expect("accepted").to_string(), expected);
                assert_eq!(queue.borrow().next_arrival, arrivals);
            }
            assert_eq!(queue.len().expect("a length"), 1);
            let keys = py.eval(c"['k1', 'k2', '\\ud800', 1]", None, None);
            let keys: Vec<Bound<'_, PyAny>> = keys.expect("a list").extract().expect("keys");
            let held = keys.iter().map(|key| queue.contains(key).expect("a bool"));
            assert!(held.eq([true, false, false, false]));
        });
    }

    #[test]
    fn a_cloned_payload_is_the_same_object() {
        Python::attach(|py| {
            let payload = PyObj(PyDict::new(py).into_any().unbind());
            assert!(payload.clone().0.is(&payload.0));
        });
    }
}
