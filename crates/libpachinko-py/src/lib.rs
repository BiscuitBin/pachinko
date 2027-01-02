//! Python bindings (`PyO3`) for [`libpachinko`] and for the pocket.

mod pocket;

use pyo3::prelude::*;

/// Returns the version of the underlying `libpachinko` crate.
#[pyfunction]
const fn version() -> &'static str {
    libpachinko::version()
}

/// Native extension module exposed as `libpachinko._native`.
#[pymodule(name = "_native")]
fn native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(version, module)?)?;
    module.add_class::<pocket::NativePocket>()
}

#[cfg(test)]
mod tests {
    use pyo3::prelude::*;

    #[test]
    fn version_matches_library_crate() {
        assert_eq!(super::version(), libpachinko::version());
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
            assert_eq!(ver, libpachinko::version());
        });
    }
}
