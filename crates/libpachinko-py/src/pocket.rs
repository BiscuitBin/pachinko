//! The native half of the Python `Pocket`.
//!
//! A call checks and converts its arguments, makes one call on the Rust pocket, and returns plain
//! values. An enum crosses as the value of its Python member. The Python half builds the public
//! answer after that, when the pocket is free again.

use pocket::{
    HeldView, Mark, NewRecord, Place, Pocket, PocketFate, PublishOutcome, RankMemoryKind, Refusal,
    ShedReason, ShedVersion,
};
use pyo3::exceptions::{PyTypeError, PyValueError};
use pyo3::gc::{PyTraverseError, PyVisit};
use pyo3::prelude::*;
use pyo3::types::{PyInt, PyString};

/// Any Python object, as a payload or a note. `Py` has no `Clone`, because a clone needs Python.
struct Object(Py<PyAny>);

impl Clone for Object {
    fn clone(&self) -> Self {
        Python::attach(|py| Self(self.0.clone_ref(py)))
    }
}

/// A key, a rank and a payload to publish, with their types checked and their values not.
type RecordArgument<'py> = (Bound<'py, PyString>, Bound<'py, PyInt>, Py<PyAny>);

/// A key, a rank, a payload and a mark.
type HeldRow = (String, i64, Py<PyAny>, &'static str);

/// A key, a rank, a payload, a reason and a note.
type ShedRow = (String, i64, Py<PyAny>, &'static str, Option<Py<PyAny>>);

#[pyclass(name = "_NativePocket")]
pub(crate) struct NativePocket {
    pocket: Pocket<Object, Object>,
}

// PyO3 checks the type of every argument before the body of a call runs.
#[pymethods]
impl NativePocket {
    /// Returns the pocket, and how many numbers were used.
    #[staticmethod]
    fn create(
        key: &Bound<'_, PyString>,
        next_number: &Bound<'_, PyInt>,
        record: RecordArgument<'_>,
        rank_memory: Option<&str>,
    ) -> PyResult<(Self, u8)> {
        let key = key.to_str()?.to_owned();
        let record = new_record(record)?;
        let next_number = number(next_number)?;
        let rank_memory = match rank_memory {
            None => None,
            Some("every_key") => Some(RankMemoryKind::EveryKey),
            Some(other) => return Err(PyValueError::new_err(other.to_owned())),
        };
        let created = Pocket::create(key, next_number, record, rank_memory).map_err(refused)?;
        let pocket = created.pocket;
        Ok((Self { pocket }, created.used))
    }

    /// Returns the outcome, the shed version, whether the pocket was revived, and how many numbers
    /// were used.
    fn publish(
        &mut self,
        record: RecordArgument<'_>,
        next_number: &Bound<'_, PyInt>,
    ) -> PyResult<(&'static str, Option<ShedRow>, bool, u8)> {
        let record = new_record(record)?;
        let published = self.pocket.publish(record, number(next_number)?);
        let published = published.map_err(refused)?;
        let shed = published.shed.map(shed_row);
        let outcome = outcome_value(published.outcome);
        Ok((outcome, shed, published.revived, published.used))
    }

    fn pull(&mut self, limit: &Bound<'_, PyInt>) -> PyResult<Vec<HeldRow>> {
        let records = self.pocket.pull(nearest(limit)?).map_err(refused)?;
        Ok(records.into_iter().map(held_row).collect())
    }

    fn ack(&mut self, record_key: &Bound<'_, PyString>) -> PyResult<()> {
        let record_key = self.key_to_mark(record_key)?;
        self.pocket.ack(record_key).map_err(refused)
    }

    fn nack(&mut self, record_key: &Bound<'_, PyString>, note: Option<Py<PyAny>>) -> PyResult<()> {
        let record_key = self.key_to_mark(record_key)?;
        let marked = self.pocket.nack(record_key, note.map(Object));
        marked.map_err(refused)
    }

    /// Returns the fate of the pocket and the versions shed.
    fn end_hold(
        &mut self,
        place: &str,
        position: Option<&Bound<'_, PyInt>>,
    ) -> PyResult<(&'static str, Vec<ShedRow>)> {
        let place = match (place, position) {
            ("keep", None) => Place::Keep,
            ("move", Some(position)) => Place::Move(number(position)?),
            ("park", None) => Place::Park,
            _ => {
                return Err(PyTypeError::new_err(
                    "Place.MOVE needs a position, and only it",
                ));
            }
        };
        let ended = self.pocket.end_hold(place).map_err(refused)?;
        let shed = ended.shed.into_iter().map(shed_row).collect();
        Ok((fate_value(ended.fate), shed))
    }

    #[getter]
    fn key(&self) -> &str {
        self.pocket.key()
    }

    #[getter]
    fn position(&self) -> Option<i64> {
        self.pocket.position()
    }

    #[getter]
    const fn parked(&self) -> bool {
        self.pocket.is_parked()
    }

    #[getter]
    fn is_queued(&self) -> bool {
        self.pocket.is_queued()
    }

    #[getter]
    fn is_held(&self) -> bool {
        self.pocket.is_held()
    }

    #[getter]
    fn is_idle(&self) -> bool {
        self.pocket.is_idle()
    }

    #[getter]
    fn remembered_key_count(&self) -> usize {
        self.pocket.remembered_key_count()
    }

    #[getter]
    fn held_records(&self) -> Vec<HeldRow> {
        let records = self.pocket.held_records();
        records.into_iter().map(held_row).collect()
    }

    fn __len__(&self) -> usize {
        self.pocket.len()
    }

    /// A key that is no `str`, or that has no UTF-8 form, has no record.
    fn __contains__(&self, record_key: &Bound<'_, PyAny>) -> bool {
        let record_key = record_key.extract::<&str>();
        record_key.is_ok_and(|record_key| self.pocket.contains_key(record_key))
    }

    // Python is not attached while this runs, so it must not clone an object.
    #[expect(
        clippy::same_name_method,
        reason = "`#[pymethods]` puts a trait method of this name beside it"
    )]
    fn __traverse__(&self, visit: PyVisit<'_>) -> Result<(), PyTraverseError> {
        let mut objects = self.pocket.payloads().chain(self.pocket.notes());
        objects.try_for_each(|object| visit.call(&object.0))
    }

    /// Lets go of every payload and note, and leaves a pocket that holds only `None`.
    fn __clear__(&mut self, py: Python<'_>) {
        let record = NewRecord::new(String::new(), 0, Object(py.None()));
        // A create with these numbers is never refused.
        if let Ok(created) = Pocket::create(String::new(), 0, record, None) {
            self.pocket = created.pocket;
        }
    }
}

impl NativePocket {
    /// Checks for an open hold before it reads the key, and takes a key with no UTF-8 form as the key
    /// of no record.
    fn key_to_mark<'a>(&self, record_key: &'a Bound<'_, PyString>) -> PyResult<&'a str> {
        if !self.pocket.is_held() {
            return Err(refused(Refusal::NotHeld));
        }
        let no_such_record = |_| refused(Refusal::RecordNotHeld);
        record_key.to_str().map_err(no_such_record)
    }
}

/// Stands for a value that `pocket` may add one day. No Python enum has it, so it cannot pass
/// unnoticed.
const UNKNOWN: &str = "unknown";

fn new_record((key, rank, payload): RecordArgument<'_>) -> PyResult<NewRecord<Object>> {
    let key = key.to_str()?.to_owned();
    let rank = signed_64_bit(&rank, "RankOutOfRange")?;
    Ok(NewRecord::new(key, rank, Object(payload)))
}

fn number(number: &Bound<'_, PyInt>) -> PyResult<i64> {
    signed_64_bit(number, "NumberOutOfRange")
}

/// Reads an `int`, and raises `exception` if it does not fit. That is the only way to fail here.
fn signed_64_bit(int: &Bound<'_, PyInt>, exception: &str) -> PyResult<i64> {
    let too_big = |_| refusal(exception, "it does not fit in a signed 64-bit integer");
    int.extract().map_err(too_big)
}

/// Reads a limit of any size as the nearest `i64` that means the same.
fn nearest(limit: &Bound<'_, PyInt>) -> PyResult<i64> {
    if let Ok(limit) = limit.extract() {
        return Ok(limit);
    }
    // Asks `int` itself, because a subclass can have a `<` of its own.
    let int = limit.py().get_type::<PyInt>();
    let negative = int.call_method1("__lt__", (limit, 0))?.is_truthy()?;
    Ok(if negative { i64::MIN } else { i64::MAX })
}

/// The public exception for a refusal of the Rust pocket.
fn refused(reason: Refusal) -> PyErr {
    let exception = match reason {
        Refusal::NumberOutOfRange => "NumberOutOfRange",
        Refusal::EqualRank => "EqualRank",
        Refusal::PocketNotClaimable => "PocketNotClaimable",
        Refusal::NotHeld => "NotHeld",
        Refusal::RecordNotHeld => "RecordNotHeld",
        Refusal::MarkConflict => "MarkConflict",
        _ => "Refusal",
    };
    refusal(exception, &reason.to_string())
}

/// Makes the exception of the Python package that has this name.
// If Python fails on the way, this is that error, and the pocket is still unchanged. PyO3's
// `import_exception!` would panic.
fn refusal(exception: &str, text: &str) -> PyErr {
    Python::attach(|py| {
        let module = py.import("libpachinko._exceptions");
        let class = module.and_then(|module| module.getattr(exception));
        let made = class.and_then(|class| class.call1((text,)));
        made.map_or_else(|error| error, PyErr::from_value)
    })
}

const fn outcome_value(outcome: PublishOutcome) -> &'static str {
    match outcome {
        PublishOutcome::NewKey => "new_key",
        PublishOutcome::Superseded => "superseded",
        PublishOutcome::Stale => "stale",
        _ => UNKNOWN,
    }
}

const fn fate_value(fate: PocketFate) -> &'static str {
    match fate {
        PocketFate::Queued => "queued",
        PocketFate::Idle => "idle",
        PocketFate::Parked => "parked",
        _ => UNKNOWN,
    }
}

fn held_row(view: HeldView<Object>) -> HeldRow {
    let mark = match view.mark {
        Mark::Unsettled => "unsettled",
        Mark::Acked => "acked",
        Mark::Nacked => "nacked",
        _ => UNKNOWN,
    };
    (view.key, view.rank, view.payload.0, mark)
}

fn shed_row(shed: ShedVersion<Object, Object>) -> ShedRow {
    let reason = match shed.reason {
        ShedReason::Superseded => "superseded",
        ShedReason::Stale => "stale",
        ShedReason::Nacked => "nacked",
        _ => UNKNOWN,
    };
    let note = shed.note.map(|note| note.0);
    (shed.key, shed.rank, shed.payload.0, reason, note)
}

#[cfg(test)]
mod tests {
    use std::ffi::CStr;

    use pyo3::prelude::*;
    use pyo3::types::PyDict;

    use super::NativePocket;

    /// Runs Python code with `p`, a pocket that has "k" at rank 1. The package is not installed
    /// here, so a stand-in leads to its Python files.
    fn run(code: &CStr) {
        Python::attach(|py| {
            let names = PyDict::new(py);
            let create = py.get_type::<NativePocket>().getattr("create");
            let folder = concat!(env!("CARGO_MANIFEST_DIR"), "/python/libpachinko");
            names.set_item("folder", folder).expect("a name");
            names
                .set_item("create", create.expect("a method"))
                .expect("a name");
            for code in [START, code] {
                py.run(code, Some(&names), None).expect("no error");
            }
        });
    }

    const START: &CStr = c"
import sys
import types

sys.dont_write_bytecode = True
sys.modules['libpachinko'] = types.ModuleType('libpachinko')
sys.modules['libpachinko'].__path__ = [folder]

def raised(call, *arguments):
    try:
        return call(*arguments)
    except Exception as error:
        return type(error).__name__

BIG, BROKEN = 2**63, '\\ud800'
p, used = create('p', 0, ('k', 1, 'v1'), None)
assert used == 2
";

    #[test]
    fn arguments_are_checked_by_type_and_then_in_order() {
        run(c"
for arguments, error in [
    ((BROKEN, BIG, (BROKEN, '1', 'v'), None), 'TypeError'),
    ((BROKEN, '0', (BROKEN, BIG, 'v'), None), 'TypeError'),
    (('p', BIG, (BROKEN, BIG, 'v'), None), 'UnicodeEncodeError'),
    (('p', BIG, ('k', BIG, 'v'), None), 'RankOutOfRange'),
    (('p', BIG, ('k', 1, 'v'), None), 'NumberOutOfRange'),
    (('p', BIG - 1, ('k', 1, 'v'), 'every_key'), 'NumberOutOfRange'),
    (('p', 0, ('k', 1, 'v'), 'no such memory'), 'ValueError'),
]:
    assert raised(create, *arguments) == error, arguments
assert raised(p.publish, (BROKEN, BIG, 'v'), '2') == 'TypeError'
assert raised(p.publish, (BROKEN, BIG, 'v'), BIG) == 'UnicodeEncodeError'
assert raised(p.publish, ('k', -BIG - 1, 'v'), BIG) == 'RankOutOfRange'
assert raised(p.publish, ('k', 1, 'v'), -BIG - 1) == 'NumberOutOfRange'
assert raised(p.publish, ('k', 1, 'v'), 2) == 'EqualRank'
for mark in (p.ack, lambda key: p.nack(key, None)):
    assert raised(mark, 1) == 'TypeError'
    assert raised(mark, BROKEN) == 'NotHeld'
for arguments, error in [
    (('move', None), 'TypeError'),
    (('keep', BIG), 'TypeError'),
    (('park', BIG), 'TypeError'),
    (('move', BIG), 'NumberOutOfRange'),
    (('move', 2), 'NotHeld'),
]:
    assert raised(p.end_hold, *arguments) == error, arguments
assert (p.key, p.position, p.is_queued, len(p)) == ('p', 0, True, 1)
");
    }

    #[test]
    fn answers_are_plain_values() {
        run(c"
assert p.publish(('k', 2, 'v2'), 2) == (
    'superseded', ('k', 1, 'v1', 'superseded', None), False, 0
)
assert p.publish(('k', 1, 'late'), 2) == ('stale', ('k', 1, 'late', 'stale', None), False, 0)
assert p.publish(('j', 1, 'w1'), 2) == ('new_key', None, False, 1)
assert p.pull(1) == [('k', 2, 'v2', 'unsettled')]
assert raised(p.ack, BROKEN) == raised(p.ack, 'j') == 'RecordNotHeld'
p.ack('k')
assert raised(p.nack, 'k', None) == 'MarkConflict'
p.pull(1)
p.nack('j', 'bad')
assert p.held_records == [('k', 2, 'v2', 'acked'), ('j', 1, 'w1', 'nacked')]
assert p.end_hold('move', 3) == ('idle', [('j', 1, 'w1', 'nacked', 'bad')])
assert p.is_idle and p.remembered_key_count == 2
assert raised(p.pull, 0) == 'PocketNotClaimable'
p.publish(('k', 3, 'v3'), 3)
p.pull(1)
assert p.is_held and p.end_hold('keep', None) == ('queued', [])
p.pull(1)
assert p.end_hold('park', None) == ('parked', []) and p.parked and p.position is None
assert ['k' in p, 'j' in p, BROKEN in p, 1 in p] == [True, False, False, False]
");
    }

    #[test]
    fn a_limit_can_have_any_size() {
        run(c"
assert p.pull(-10**100) == p.pull(0) == [] and not p.is_held
assert p.pull(10**100) == [('k', 1, 'v1', 'unsettled')]
");
    }
}
