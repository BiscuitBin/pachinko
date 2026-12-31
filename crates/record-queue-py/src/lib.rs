//! Python bindings (`PyO3`) for [`record_queue`].

mod queue;

use pyo3::prelude::*;

/// Returns the version of the underlying `record-queue` crate.
#[pyfunction]
const fn version() -> &'static str {
    record_queue::version()
}

/// Native extension module exposed as `record_queue._native`.
#[pymodule(name = "_native")]
fn native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(version, module)?)?;
    module.add_class::<queue::NativeQueue>()?;
    module.add(
        "_NativeRefusal",
        module.py().get_type::<queue::_NativeRefusal>(),
    )
}

#[cfg(test)]
mod tests {
    use pyo3::prelude::*;

    #[test]
    fn version_matches_core_crate() {
        assert_eq!(super::version(), record_queue::version());
    }

    #[test]
    fn native_module_registers_version() {
        Python::attach(|py| {
            let module = PyModule::new(py, "_native").expect("create test module");
            super::native(&module).expect("register native module");
            let ver: String = module
                .getattr("version")
                .expect("lookup version")
                .call0()
                .expect("call version")
                .extract()
                .expect("extract string");
            assert_eq!(ver, record_queue::version());
        });
    }
}
