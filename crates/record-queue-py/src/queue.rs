//! The native half of `record_queue.RecordQueue`.
//!
//! Outcomes and shed reasons cross to Python as string tags, and a refusal as a
//! [`_NativeRefusal`] that carries one. The Python package turns each tag into its public type.

use pyo3::exceptions::{PyException, PyRuntimeError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use pyo3::types::{PyInt, PyList};
use record_queue::{
    HeldSet, HeldView, PublishOutcome, RecordQueue, Refusal, ShedReason, ShedVersion,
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
    /// The open held set, and the Python object that stands for it.
    open: Option<(HeldSet, Py<PyAny>)>,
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

    /// Makes `held_set` the open held set, unless the pull takes no record.
    // It returns no records, because a failure on their way to the caller would lose them.
    fn pull(&mut self, limit: Option<&Bound<'_, PyAny>>, held_set: Py<PyAny>) -> PyResult<()> {
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        self.queue.pull(limit).map_err(refusal_to_python)?;
        self.open = self.queue.open_held_set().map(|core| (core, held_set));
        Ok(())
    }

    /// Pulls into `held_set`, and returns only the records this adds.
    ///
    /// Returns `None` and changes nothing if `held_set` is not the open one.
    fn pull_more(
        &mut self,
        limit: Option<&Bound<'_, PyAny>>,
        held_set: &Bound<'_, PyAny>,
    ) -> PyResult<Option<Vec<HeldRow>>> {
        let Some((core, _)) = self.open.as_ref().filter(|(_, open)| held_set.is(open)) else {
            return Ok(None);
        };
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        let records = self.queue.pull_more(core, limit);
        records
            .map(|records| Some(held_to_python(records)))
            .map_err(refusal_to_python)
    }

    /// Returns the open held set, if there is one.
    fn open_set(&self, py: Python<'_>) -> Option<Py<PyAny>> {
        self.open.as_ref().map(|(_, open)| open.clone_ref(py))
    }

    /// Returns the records of `held_set`, or an empty list if it is not the open one.
    fn held(&self, held_set: &Bound<'_, PyAny>) -> Vec<HeldRow> {
        if !self
            .open
            .as_ref()
            .is_some_and(|(_, open)| held_set.is(open))
        {
            return Vec::new();
        }
        held_to_python(self.queue.held_records())
    }

    /// Ends `held_set` and adds the versions it shed to `shed`, in the core's order.
    ///
    /// Does nothing if `held_set` is not the open one.
    // It returns no versions, because a failure on their way to the caller would lose them.
    fn end(&mut self, held_set: &Bound<'_, PyAny>, shed: &Bound<'_, PyList>) -> PyResult<()> {
        let Some((core, _)) = self.open.take_if(|(_, open)| held_set.is(&*open)) else {
            return Ok(());
        };
        let versions = self.queue.end(&core).map_err(refusal_to_python)?;
        versions
            .into_iter()
            .try_for_each(|version| shed.append(shed_to_python(version)?))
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
        visit.call(self.open.as_ref().map(|(_, open)| open))?;
        self.queue
            .payloads()
            .try_for_each(|payload| visit.call(&payload.0))
    }

    fn __clear__(&mut self) {
        self.open = None;
        self.queue = RecordQueue::new();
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

    /// The rows that the native `held` gives for a held set. Any object can stand for one.
    fn rows_of(queue: &Bound<'_, NativeQueue>, held_set: &Bound<'_, PyDict>) -> String {
        let rows = queue.call_method1("held", (held_set,));
        rows.expect("rows").to_string()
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
            queue.call_method1("pull", (1, py.None())).expect("no hold");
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
    fn held_gives_the_rows_of_a_pull_with_a_limit_of_any_size() {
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
                let set = PyDict::new(py);
                let held = || rows_of(&queue, &set);
                assert_eq!(held(), "[]");
                queue.call_method1("pull", (limit, &set)).expect("no hold");
                let open = queue.call_method0("open_set").expect("a held set or None");
                assert_eq!(!open.is_none(), expected != "[]");
                assert_eq!(held(), expected);
                // A waiting version is not the one handed out.
                queue
                    .call_method1("publish", ("b", 2, "y"))
                    .expect("accepted");
                assert_eq!(held(), expected);
            }
        });
    }

    #[test]
    fn a_limit_is_checked_before_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("k1", 1)], py);
            assert_eq!(
                refused(queue.call_method1("pull", ("1", py.None())), py),
                "TypeError"
            );
            queue.call_method1("pull", (1, py.None())).expect("no hold");
            assert_eq!(
                refused(queue.call_method1("pull", ("1", py.None())), py),
                "TypeError"
            );
            let open = refused(queue.call_method1("pull", (0, py.None())), py);
            assert_eq!(open, "_NativeRefusal: already_held");
        });
    }

    #[test]
    fn pulling_more_answers_in_rows_and_needs_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("c", 1), ("b", 1), ("a", 1)], py);
            let (set, other) = (PyDict::new(py), PyDict::new(py));
            let pull_more = |limit, held_set| {
                let limit = py.eval(limit, None, None).expect("a limit");
                queue.call_method1("pull_more", (limit, held_set))
            };
            assert!(pull_more(c"'1'", &set).expect("no answer").is_none());
            queue.call_method1("pull", (1, &set)).expect("no hold");
            assert!(pull_more(c"'1'", &other).expect("no answer").is_none());
            assert_eq!(refused(pull_more(c"'1'", &set), py), "TypeError");
            for (limit, expected) in [
                (c"-10**100", "[]"),
                (c"1", "[('b', 1, 'x')]"),
                (c"10**100", "[('a', 1, 'x')]"),
                (c"None", "[]"),
            ] {
                let rows = pull_more(limit, &set).expect("an open hold");
                assert_eq!(rows.to_string(), expected);
            }
            assert_eq!(queue.borrow().queue.held_records().len(), 3);
        });
    }

    #[test]
    fn an_end_answers_in_rows_by_position_and_queues_at_the_arrivals_spent() {
        Python::attach(|py| {
            let queue = queue_of(&[("c", 1), ("b", 1), ("a", 1)], py);
            let (set, later) = (PyDict::new(py), PyDict::new(py));
            let end = || {
                let shed = PyList::empty(py);
                let answer = queue.call_method1("end", (&set, &shed));
                answer.expect("an open held set, or nothing to do");
                shed.to_string()
            };
            queue.call_method1("pull", (2, &set)).expect("no hold");
            // "b" and "c" are deferred. "Z" is new, and sorts before the keys that arrived first.
            for (key, rank) in [("b", 2), ("c", 2), ("Z", 1)] {
                let answer = queue.call_method1("publish", (key, rank, "y"));
                answer.expect("accepted");
            }
            assert_eq!(
                end(),
                "[('c', 1, 'x', 'superseded', None), ('b', 1, 'x', 'superseded', None)]"
            );
            // Neither call reaches the later held set.
            let pull = queue.call_method1("pull", (py.None(), &later));
            pull.expect("no hold");
            queue
                .call_method1("publish", ("c", 3, "z"))
                .expect("accepted");
            assert_eq!(end(), "[]");
            assert_eq!(rows_of(&queue, &set), "[]");
            assert_eq!(
                rows_of(&queue, &later),
                "[('c', 2, 'y'), ('b', 2, 'y'), ('a', 1, 'x'), ('Z', 1, 'y')]"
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
