//! The native half of `record_queue.RecordQueue`.
//!
//! Outcomes, marks and shed reasons cross to Python as string tags, and a refusal as a
//! [`_NativeRefusal`] that carries one. The Python package turns each tag into its public type. It
//! names a rank memory by a tag too.

use pyo3::exceptions::{PyException, PyRuntimeError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use pyo3::types::{PyDict, PyInt, PyList, PyString};
use record_queue::{
    HeldSet, HeldView, PublishOutcome, PullOutcome, RankMemoryKind, RecordQueue, Refusal,
    ShedReason, ShedVersion,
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

#[pyclass(name = "_NativeQueue")]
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
    #[pyo3(signature = (rank_memory = None))]
    fn new(rank_memory: Option<&str>) -> PyResult<Self> {
        Ok(Self {
            queue: match rank_memory {
                None => RecordQueue::new(),
                Some("every_key") => RecordQueue::with_rank_memory(RankMemoryKind::EveryKey),
                Some(_) => return Err(PyRuntimeError::new_err("unexpected rank memory")),
            },
            next_arrival: 0,
            open: None,
        })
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

    /// Makes `held_set` the open held set and adds its records to `rows`, unless the pull takes
    /// none.
    // Returning them instead would lose them if anything failed on their way to the caller.
    fn pull(
        &mut self,
        limit: Option<&Bound<'_, PyAny>>,
        held_set: Py<PyAny>,
        rows: &Bound<'_, PyList>,
    ) -> PyResult<()> {
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        match self.queue.pull(limit).map_err(refusal_to_python)? {
            PullOutcome::Held {
                held_set: core,
                records,
            } => {
                self.open = Some((core, held_set));
                add_rows(rows, records)
            }
            PullOutcome::NothingHeld => Ok(()),
            _ => Err(PyRuntimeError::new_err("unexpected pull outcome")),
        }
    }

    /// Pulls into `held_set`, adds the new records to `rows`, and returns only those.
    ///
    /// Returns `None` and changes nothing if `held_set` is not the open one.
    fn pull_more<'py>(
        &mut self,
        limit: Option<&Bound<'_, PyAny>>,
        held_set: &Bound<'_, PyAny>,
        rows: &Bound<'py, PyList>,
    ) -> PyResult<Option<Bound<'py, PyList>>> {
        let Ok(core) = self.open_core(held_set) else {
            return Ok(None);
        };
        let limit = limit.map(limit_from_python).transpose()?.flatten();
        let records = self.queue.pull_more(&core, limit);
        let start = rows.len();
        add_rows(rows, records.map_err(refusal_to_python)?)?;
        Ok(Some(rows.get_slice(start, rows.len())))
    }

    /// Acks `key` in `held_set`, and adds its tag to `marks`.
    // Python need not do anything more, so a mark is in the core and in `marks`, or in neither. The
    // key is converted in the body, so an ended set is refused before a broken key.
    fn ack(
        &mut self,
        key: &Bound<'_, PyString>,
        held_set: &Bound<'_, PyAny>,
        marks: &Bound<'_, PyDict>,
    ) -> PyResult<()> {
        let core = self.open_core(held_set)?;
        let key = key.to_str()?;
        self.queue.ack(&core, key).map_err(refusal_to_python)?;
        marks.set_item(key, "acked")
    }

    /// Nacks `key` in `held_set`, and adds its tag to `marks`, as `ack` does.
    fn nack(
        &mut self,
        key: &Bound<'_, PyString>,
        note: Option<Py<PyAny>>,
        held_set: &Bound<'_, PyAny>,
        marks: &Bound<'_, PyDict>,
    ) -> PyResult<()> {
        let core = self.open_core(held_set)?;
        let key = key.to_str()?;
        let answer = self.queue.nack(&core, key, note.map(PyObj));
        answer.map_err(refusal_to_python)?;
        marks.set_item(key, "nacked")
    }

    /// Returns the open held set, if there is one.
    fn open_set(&self, py: Python<'_>) -> Option<Py<PyAny>> {
        self.open.as_ref().map(|(_, open)| open.clone_ref(py))
    }

    /// Ends `held_set`, adds the versions it shed to `shed` in the core's order, and returns
    /// whether this call ended it.
    ///
    /// Returns `false` and changes nothing if `held_set` is not the open one.
    // It returns no versions, because a failure on their way to the caller would lose them.
    fn end(&mut self, held_set: &Bound<'_, PyAny>, shed: &Bound<'_, PyList>) -> PyResult<bool> {
        let Some((core, _)) = self.open.take_if(|(_, open)| held_set.is(&*open)) else {
            return Ok(false);
        };
        let versions = self.queue.end(&core).map_err(refusal_to_python)?;
        versions
            .into_iter()
            .try_for_each(|version| shed.append(shed_to_python(version)?))?;
        Ok(true)
    }

    #[getter]
    fn remembered_key_count(&self) -> usize {
        self.queue.remembered_key_count()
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
        visit.call(self.open.as_ref().map(|(_, open)| open))?;
        let mut stored = self.queue.payloads().chain(self.queue.notes());
        stored.try_for_each(|object| visit.call(&object.0))
    }

    fn __clear__(&mut self) {
        self.open = None;
        self.queue = RecordQueue::new();
    }
}

impl NativeQueue {
    /// Returns the core's held set for `held_set`, and refuses one that is not the open one.
    fn open_core(&self, held_set: &Bound<'_, PyAny>) -> PyResult<HeldSet> {
        let open = self.open.as_ref().filter(|(_, open)| held_set.is(open));
        open.map(|(core, _)| core.clone())
            .ok_or_else(|| _NativeRefusal::new_err("held_set_ended"))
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

/// Adds the key, rank and payload of each record. A record is unsettled when it is handed out.
fn add_rows(rows: &Bound<'_, PyList>, records: Vec<HeldView<PyObj>>) -> PyResult<()> {
    let mut records = records.into_iter();
    records.try_for_each(|view| rows.append((view.key, view.rank, view.payload.0)))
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
    use std::fmt::Debug;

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
        let queue = Bound::new(py, NativeQueue::new(None).expect("a queue")).expect("a queue");
        for &(key, rank) in publishes {
            let answer = queue.call_method1("publish", (key, rank, "x"));
            answer.expect("accepted");
        }
        queue
    }

    /// The rows that a pull into `held_set` adds. Any object can stand for a held set.
    fn pull<'py>(
        queue: &Bound<'py, NativeQueue>,
        limit: impl IntoPyObject<'py>,
        held_set: &Bound<'py, PyDict>,
    ) -> PyResult<Bound<'py, PyList>> {
        let rows = PyList::empty(queue.py());
        queue.call_method1("pull", (limit, held_set, &rows))?;
        Ok(rows)
    }

    /// The whole text of a native refusal, or the type name of a built-in exception.
    fn refused<T: Debug>(answer: PyResult<T>, py: Python<'_>) -> String {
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
            let queue = Bound::new(py, NativeQueue::new(None).expect("a queue")).expect("a queue");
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
            let queue = Bound::new(py, NativeQueue::new(None).expect("a queue")).expect("a queue");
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
            pull(&queue, 1, &PyDict::new(py)).expect("no hold");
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
    fn a_pull_adds_rows_and_takes_a_limit_of_any_size() {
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
                let rows = pull(&queue, limit, &PyDict::new(py)).expect("no hold");
                let open = queue.call_method0("open_set").expect("a held set or None");
                assert_eq!(!open.is_none(), expected != "[]");
                assert_eq!(rows.to_string(), expected);
            }
        });
    }

    #[test]
    fn a_limit_is_checked_before_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("k1", 1)], py);
            let set = PyDict::new(py);
            assert_eq!(refused(pull(&queue, "1", &set), py), "TypeError");
            pull(&queue, 1, &set).expect("no hold");
            assert_eq!(refused(pull(&queue, "1", &set), py), "TypeError");
            let open = refused(pull(&queue, 0, &set), py);
            assert_eq!(open, "_NativeRefusal: already_held");
        });
    }

    #[test]
    fn pulling_more_adds_rows_and_returns_them_and_needs_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("c", 1), ("b", 1), ("a", 1)], py);
            let (set, other) = (PyDict::new(py), PyDict::new(py));
            let rows = PyList::empty(py);
            let pull_more = |limit, held_set| {
                let limit = py.eval(limit, None, None).expect("a limit");
                queue.call_method1("pull_more", (limit, held_set, &rows))
            };
            assert!(pull_more(c"'1'", &set).expect("no answer").is_none());
            pull(&queue, 1, &set).expect("no hold");
            assert!(pull_more(c"None", &other).expect("no answer").is_none());
            assert_eq!(refused(pull_more(c"'1'", &set), py), "TypeError");
            for (limit, expected) in [
                (c"-10**100", "[]"),
                (c"1", "[('b', 1, 'x')]"),
                (c"10**100", "[('a', 1, 'x')]"),
                (c"None", "[]"),
            ] {
                let more = pull_more(limit, &set).expect("an open hold");
                assert_eq!(more.to_string(), expected);
            }
            assert_eq!(rows.to_string(), "[('b', 1, 'x'), ('a', 1, 'x')]");
        });
    }

    #[test]
    fn a_mark_adds_its_tag_or_is_refused_in_tags_and_needs_the_open_held_set() {
        Python::attach(|py| {
            let queue = queue_of(&[("a", 1), ("b", 1), ("c", 1)], py);
            let (set, other) = (PyDict::new(py), PyDict::new(py));
            let marks = PyDict::new(py);
            let key = |key| py.eval(key, None, None).expect("a key");
            let ack = |name, set| queue.call_method1("ack", (key(name), set, &marks));
            let nack = |name, set| queue.call_method1("nack", (key(name), "note", set, &marks));
            let ended = "_NativeRefusal: held_set_ended";
            assert_eq!(refused(ack(c"'a'", &set), py), ended);
            assert_eq!(refused(nack(c"'a'", &set), py), ended);
            pull(&queue, 2, &set).expect("no hold");
            for name in [c"'a'", c"'\\ud800'"] {
                assert_eq!(refused(ack(name, &other), py), ended);
                assert_eq!(refused(nack(name, &other), py), ended);
            }
            assert!(marks.is_empty());
            for _ in 0..2 {
                ack(c"'a'", &set).expect("a is held");
                nack(c"'b'", &set).expect("b is held");
            }
            for (name, expected) in [
                (c"'c'", "_NativeRefusal: record_not_held"),
                (c"'\\ud800'", "UnicodeEncodeError"),
            ] {
                assert_eq!(refused(ack(name, &set), py), expected);
                assert_eq!(refused(nack(name, &set), py), expected);
            }
            let conflict = "_NativeRefusal: mark_conflict";
            assert_eq!(refused(ack(c"'b'", &set), py), conflict);
            assert_eq!(refused(nack(c"'a'", &set), py), conflict);
            assert_eq!(marks.to_string(), "{'a': 'acked', 'b': 'nacked'}");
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
                let ended: bool = answer
                    .and_then(|value| value.extract())
                    .expect("an open held set, or nothing to do");
                (ended, shed.to_string())
            };
            pull(&queue, 2, &set).expect("no hold");
            let nacked = queue.call_method1("nack", ("c", "n", &set, PyDict::new(py)));
            nacked.expect("c is held");
            // "d" and "Z" arrive on either side of the newer "c". At the same arrival as one of
            // them, "c" would go on the other side of it.
            for (key, rank) in [("b", 2), ("d", 1), ("c", 2), ("Z", 1)] {
                let answer = queue.call_method1("publish", (key, rank, "y"));
                answer.expect("accepted");
            }
            assert_eq!(
                end(),
                (
                    true,
                    "[('c', 1, 'x', 'nacked', 'n'), ('b', 1, 'x', 'superseded', None)]".to_owned(),
                )
            );
            // The end of the first held set does not reach the later one.
            let rows = pull(&queue, py.None(), &later).expect("no hold");
            assert_eq!(end(), (false, "[]".to_owned()));
            let open = queue.call_method0("open_set").expect("an open hold");
            assert!(open.is(&later));
            assert_eq!(
                rows.to_string(),
                "[('b', 2, 'y'), ('a', 1, 'x'), ('d', 1, 'y'), ('c', 2, 'y'), ('Z', 1, 'y')]"
            );
        });
    }

    #[test]
    fn a_rank_memory_comes_from_its_tag_and_counts_keys() {
        Python::attach(|py| {
            let class = py.get_type::<NativeQueue>();
            let unknown = refused(class.call1(("no such memory",)), py);
            assert_eq!(unknown, "RuntimeError");
            let (every_key, default) = (class.call1(("every_key",)), class.call0());
            for queue in [every_key, default] {
                let queue = queue.expect("a queue").cast_into::<NativeQueue>();
                let queue = queue.expect("its type");
                queue
                    .call_method1("publish", ("k1", 1, "x"))
                    .expect("a new key");
                let set = PyDict::new(py);
                pull(&queue, 1, &set).expect("no hold");
                let acked = queue.call_method1("ack", ("k1", &set, PyDict::new(py)));
                acked.expect("k1 is held");
                assert_eq!(queue.borrow().remembered_key_count(), 0);
                let ended = queue.call_method1("end", (&set, PyList::empty(py)));
                ended.expect("an open hold");
                assert_eq!(queue.borrow().remembered_key_count(), 1);
            }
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
