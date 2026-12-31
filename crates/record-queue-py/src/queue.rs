//! The native half of `record_queue.RecordQueue`.
//!
//! Outcomes and shed reasons cross to Python as string tags, and a refusal as a
//! [`_NativeRefusal`] that carries one. The Python package turns each tag into its public type.

use pyo3::exceptions::{PyException, PyRuntimeError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use pyo3::types::{PyInt, PyList};
use record_queue::{
    HeldSet, HeldView, PublishOutcome, PullOutcome, RecordQueue, Refusal, ShedReason, ShedVersion,
};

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

/// The key, rank and payload of a held record. A record is unsettled when it is handed out.
type HeldRow = (String, i64, Py<PyAny>);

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

    /// Returns the records a pull holds, or an empty list if it opened no held set.
    fn pull(&mut self, limit: Option<&Bound<'_, PyAny>>) -> PyResult<Vec<HeldRow>> {
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        match self.queue.pull(limit).map_err(refusal_to_python)? {
            PullOutcome::Held { records, .. } => Ok(held_to_python(records)),
            PullOutcome::NothingHeld => Ok(Vec::new()),
            _ => Err(PyRuntimeError::new_err("unexpected pull outcome")),
        }
    }

    /// Pulls into the open held set, and returns only the records this adds.
    fn pull_more(&mut self, limit: Option<&Bound<'_, PyAny>>) -> PyResult<Vec<HeldRow>> {
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        let records = self.queue.pull_more(&self.open_held_set()?, limit);
        records.map(held_to_python).map_err(refusal_to_python)
    }

    /// Acks a key in the open held set.
    fn ack(&mut self, key: &str) -> PyResult<()> {
        let answer = self.queue.ack(&self.open_held_set()?, key);
        answer.map_err(refusal_to_python)
    }

    /// Nacks a key in the open held set.
    fn nack(&mut self, key: &str, note: Option<Py<PyAny>>) -> PyResult<()> {
        let held_set = self.open_held_set()?;
        let answer = self.queue.nack(&held_set, key, note.map(PyObj));
        answer.map_err(refusal_to_python)
    }

    /// Ends the open held set, and appends the versions this sheds to `rows` in the core's order.
    ///
    /// The caller's code can run before Python stores what a call returns, so nothing is returned.
    fn end(&mut self, rows: &Bound<'_, PyList>) -> PyResult<()> {
        let shed = self.queue.end(&self.open_held_set()?);
        let shed = shed.map_err(refusal_to_python)?;
        shed.into_iter()
            .try_for_each(|shed| rows.append(shed_to_python(shed)?))
    }

    fn __len__(&self) -> usize {
        self.queue.len()
    }

    fn __contains__(&self, key: &Bound<'_, PyAny>) -> bool {
        key.extract::<&str>()
            .is_ok_and(|key| self.queue.contains_key(key))
    }

    // Python forbids attaching here, so this must not clone a payload or a note.
    #[expect(
        clippy::same_name_method,
        reason = "`#[pymethods]` puts a trait method of this name beside it"
    )]
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        let mut stored = self.queue.payloads().chain(self.queue.notes());
        stored.try_for_each(|object| visit.call(&object.0))
    }

    fn __clear__(&mut self) {
        self.queue = RecordQueue::new();
    }
}

impl NativeQueue {
    fn open_held_set(&self) -> PyResult<HeldSet> {
        let held_set = self.queue.open_held_set();
        held_set.ok_or_else(|| PyRuntimeError::new_err("no held set is open"))
    }
}

fn rank_from_python(rank: &Bound<'_, PyAny>) -> PyResult<i64> {
    let rank = rank.cast::<PyInt>()?;
    // An `int` fails to convert only when it does not fit.
    rank.extract()
        .map_err(|_| _NativeRefusal::new_err("rank_out_of_range"))
}

/// Converts a limit of any size. One too large for the core is more than a queue can store.
fn limit_from_python(limit: &Bound<'_, PyAny>) -> PyResult<Option<i64>> {
    let limit = limit.cast::<PyInt>()?;
    // An `int` fails to convert only when it does not fit.
    if let Ok(limit) = limit.extract::<i64>() {
        return Ok(Some(limit.max(0)));
    }
    // `int`'s own comparison, because a subclass can replace `<`.
    let int = limit.py().get_type::<PyInt>();
    let negative = int.call_method1("__lt__", (limit, 0))?.is_truthy()?;
    Ok(negative.then_some(0))
}

fn refusal_to_python(refusal: Refusal) -> PyErr {
    match refusal {
        Refusal::EqualRank => _NativeRefusal::new_err("equal_rank"),
        Refusal::AlreadyHeld => _NativeRefusal::new_err("already_held"),
        Refusal::RecordNotHeld => _NativeRefusal::new_err("record_not_held"),
        Refusal::MarkConflict => _NativeRefusal::new_err("mark_conflict"),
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

fn held_to_python(records: Vec<HeldView<PyObj>>) -> Vec<HeldRow> {
    let rows = records.into_iter();
    rows.map(|view| (view.key, view.rank, view.payload.0))
        .collect()
}

fn shed_to_python(shed: ShedVersion<PyObj, PyObj>) -> PyResult<ShedRow> {
    let reason = match shed.reason {
        ShedReason::Superseded => "superseded",
        ShedReason::Stale => "stale",
        ShedReason::Nacked => "nacked",
        _ => return Err(PyRuntimeError::new_err("unexpected shed reason")),
    };
    let note = shed.note.map(|note| note.0);
    Ok((shed.key, shed.rank, shed.payload.0, reason, note))
}

#[cfg(test)]
mod tests {
    use pyo3::prelude::*;
    use pyo3::types::{PyDict, PyList};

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

    /// A queue after it accepts each `(key, rank)`.
    fn queue_of<'py>(publishes: &[(&str, i64)], py: Python<'py>) -> Bound<'py, NativeQueue> {
        let queue = Bound::new(py, NativeQueue::new()).expect("a queue");
        for &(key, rank) in publishes {
            let answer = queue.call_method1("publish", (key, rank, "x"));
            answer.expect("accepted");
        }
        queue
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
    fn a_new_key_is_stored_at_the_arrival_its_publish_spent() {
        // Probes at the same arrival, with keys on both sides, go around `key` only if it is stored
        // at that arrival.
        let keys_around = |queue: &NativeQueue, key: &str, arrival, py: Python<'_>| {
            let mut core = queue.queue.clone();
            for probe in ["", "z"] {
                let result = core.publish(probe.to_owned(), 1, arrival, PyObj(py.None()));
                result.expect("a new key");
            }
            core.pull(None).expect("no held set is open");
            let keys = core.held_records().into_iter().map(|view| view.key);
            keys.filter(|stored| ["", key, "z"].contains(&stored.as_str()))
                .collect::<Vec<_>>()
        };
        Python::attach(|py| {
            let queue = queue_of(&[("b", 5), ("b", 6), ("a", 1)], py);
            let queue = queue.borrow();
            assert_eq!(keys_around(&queue, "b", 0, py), ["", "b", "z"]);
            assert_eq!(keys_around(&queue, "a", 2, py), ["", "a", "z"]);
        });
    }

    #[test]
    fn each_accepted_publish_spends_an_arrival_while_a_held_set_is_open() {
        Python::attach(|py| {
            let queue = queue_of(&[("k1", 1)], py);
            queue.call_method1("pull", (1,)).expect("no hold");
            // Deferred, deferred again, stale and a new key.
            let accepted = [("k1", 2), ("k1", 3), ("k1", 1), ("k2", 1)];
            for ((key, rank), arrivals) in accepted.into_iter().zip(2..) {
                let answer = queue.call_method1("publish", (key, rank, "x"));
                answer.expect("accepted");
                assert_eq!(queue.borrow().next_arrival, arrivals, "{key} at {rank}");
            }
            let equal = queue.call_method1("publish", ("k1", 3, "x"));
            assert_eq!(refused(equal, py), "_NativeRefusal: equal_rank");
            assert_eq!(queue.borrow().next_arrival, 5);
        });
    }

    #[test]
    fn a_pull_answers_in_rows_and_takes_a_limit_of_any_size() {
        Python::attach(|py| {
            let both = "[('b', 1, 'x'), ('a', 1, 'x')]";
            for (limit, expected) in [
                (c"None", both),
                (c"1", "[('b', 1, 'x')]"),
                (c"2**63 - 1", both),
                (c"2**63", both),
                (c"0", "[]"),
                (c"-1", "[]"),
                (c"-2**63 - 1", "[]"),
            ] {
                let queue = queue_of(&[("b", 1), ("a", 1)], py);
                let limit = py.eval(limit, None, None).expect("a limit");
                let rows = queue.call_method1("pull", (limit,)).expect("no hold");
                assert_eq!(rows.to_string(), expected);
                let held = queue.borrow().queue.held_records().len();
                assert_eq!(rows.len().expect("a list"), held);
            }
        });
    }

    #[test]
    fn a_limit_is_checked_before_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("k1", 1)], py);
            assert_eq!(refused(queue.call_method1("pull", ("1",)), py), "TypeError");
            queue.call_method1("pull", (1,)).expect("no hold");
            assert_eq!(refused(queue.call_method1("pull", ("1",)), py), "TypeError");
            let open = refused(queue.call_method1("pull", (0,)), py);
            assert_eq!(open, "_NativeRefusal: already_held");
        });
    }

    #[test]
    fn pulling_more_answers_in_rows_and_needs_an_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("c", 1), ("b", 1), ("a", 1)], py);
            let pull_more = |limit| {
                let limit = py.eval(limit, None, None).expect("a limit");
                queue.call_method1("pull_more", (limit,))
            };
            assert_eq!(refused(pull_more(c"None"), py), "RuntimeError");
            queue.call_method1("pull", (1,)).expect("no hold");
            assert_eq!(refused(pull_more(c"'1'"), py), "TypeError");
            for (limit, expected) in [
                (c"-10**100", "[]"),
                (c"1", "[('b', 1, 'x')]"),
                (c"10**100", "[('a', 1, 'x')]"),
                (c"None", "[]"),
            ] {
                let rows = pull_more(limit).expect("an open hold");
                assert_eq!(rows.to_string(), expected);
            }
            assert_eq!(queue.borrow().queue.held_records().len(), 3);
        });
    }

    #[test]
    fn a_mark_is_refused_in_tags_and_needs_an_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("a", 1), ("b", 1), ("c", 1)], py);
            let key = |key| py.eval(key, None, None).expect("a key");
            let ack = |name| queue.call_method1("ack", (key(name),));
            let nack = |name| queue.call_method1("nack", (key(name), "note"));
            assert_eq!(refused(ack(c"'a'"), py), "RuntimeError");
            assert_eq!(refused(nack(c"'a'"), py), "RuntimeError");
            queue.call_method1("pull", (2,)).expect("no hold");
            ack(c"'a'").expect("a is held");
            nack(c"'b'").expect("b is held");
            for (name, expected) in [
                (c"'c'", "_NativeRefusal: record_not_held"),
                (c"'\\ud800'", "UnicodeEncodeError"),
                (c"1", "TypeError"),
            ] {
                assert_eq!(refused(ack(name), py), expected);
                assert_eq!(refused(nack(name), py), expected);
            }
            let conflict = "_NativeRefusal: mark_conflict";
            assert_eq!(refused(ack(c"'b'"), py), conflict);
            assert_eq!(refused(nack(c"'a'"), py), conflict);
        });
    }

    #[test]
    fn an_end_answers_in_rows_by_position_and_queues_at_the_arrivals_spent() {
        Python::attach(|py| {
            let queue = queue_of(&[("c", 1), ("b", 1), ("a", 1)], py);
            let shed = PyList::empty(py);
            let end = || queue.call_method1("end", (&shed,));
            queue.call_method1("pull", (2,)).expect("no hold");
            queue.call_method1("nack", ("c", "n")).expect("c is held");
            // "d" and "Z" arrive on either side of the newer "c". At the same arrival as one of
            // them, "c" would go on the other side of it.
            for (key, rank) in [("b", 2), ("d", 1), ("c", 2), ("Z", 1)] {
                let answer = queue.call_method1("publish", (key, rank, "y"));
                answer.expect("accepted");
            }
            end().expect("an open hold");
            assert_eq!(
                shed.to_string(),
                "[('c', 1, 'x', 'nacked', 'n'), ('b', 1, 'x', 'superseded', None)]"
            );
            assert_eq!(refused(end(), py), "RuntimeError");
            let rows = queue.call_method1("pull", (py.None(),)).expect("no hold");
            assert_eq!(
                rows.to_string(),
                "[('b', 2, 'y'), ('a', 1, 'x'), ('d', 1, 'y'), ('c', 2, 'y'), ('Z', 1, 'y')]"
            );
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
