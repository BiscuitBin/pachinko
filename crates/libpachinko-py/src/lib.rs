//! Python bindings (`PyO3`) for [`libpachinko`] and for the pocket.

mod board;
mod clock;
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
    module.add_class::<clock::PyFakeClock>()?;
    module.add_class::<board::NativeBoard>()?;
    module.add_class::<pocket::NativePocket>()
}

#[cfg(test)]
mod tests {
    use pyo3::prelude::*;
    use pyo3::types::IntoPyDict;
    use pyo3::wrap_pymodule;

    #[test]
    fn version_matches_library_crate() {
        assert_eq!(super::version(), libpachinko::version());
    }

    /// The coverage floor counts only what a Rust test runs. So this one runs the Python tests, on
    /// the module of this build, and the bridge needs no second set of tests. The smoke test stays
    /// out, because it asks for the installed package.
    #[test]
    fn the_python_tests_pass() {
        Python::attach(|py| {
            let native = wrap_pymodule!(super::native)(py);
            let names = [("native", native)].into_py_dict(py).expect("a dict");
            // Cargo runs a test in the folder of its package.
            let code = c"
import os
import sys

sys.dont_write_bytecode = True
# These options could leave tests out.
os.environ.pop('PYTEST_ADDOPTS', None)
os.environ['HYPOTHESIS_STORAGE_DIRECTORY'] = '../../target/hypothesis'
sys.path.insert(0, 'python')
sys.modules['libpachinko._native'] = native

import pytest

result = pytest.main(['-q', '-p', 'no:cacheprovider', '--ignore=tests/test_smoke.py'])
# Nothing else writes out the report, because this Python is never shut down.
sys.stdout.flush()
# Not an `assert`, which Python can be told to skip.
if result != pytest.ExitCode.OK:
    raise RuntimeError(result)
";
            py.run(code, Some(&names), None)
                .expect("every Python test passes");
        });
    }
}
