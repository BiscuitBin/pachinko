from __future__ import annotations

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
from pathlib import Path
import sys, tempfile, unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_gleam_manifest import main

GLEAM = """\
name = "demo"

[dependencies]
alpha = ">= 1.0.0 and < 2.0.0"
beta = { version = ">= 2.0.0 and < 3.0.0" }

[dev-dependencies]
gamma = ">= 3.0.0 and < 4.0.0"
"""
MANIFEST = """\
packages = [
  { name = "alpha", version = "1.0.1", requirements = ["delta"] },
  { name = "beta", version = "2.0.1", requirements = [] },
  { name = "delta", version = "4.0.1", requirements = [] },
  { name = "gamma", version = "3.0.1", requirements = [] },
]

[requirements]
alpha = { version = ">= 1.0.0 and < 2.0.0" }
beta = { version = ">= 2.0.0 and < 3.0.0" }
gamma = { version = ">= 3.0.0 and < 4.0.0" }
"""
FETCHED = '[packages]\nalpha = "1.0.1"\nbeta = "2.0.1"\ndelta = "4.0.1"\ngamma = "3.0.1"\n'


class CheckGleamManifestTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.project = Path(temporary.name)
        self.packages = self.project / "build/packages"
        for name in ("alpha", "beta", "delta", "gamma"):
            (self.packages / name).mkdir(parents=True)
        (self.packages / "packages.toml").write_text(FETCHED)
        (self.project / "gleam.toml").write_text(GLEAM)
        (self.project / "manifest.toml").write_text(MANIFEST)

    def check(self, *options: str) -> tuple[int, str]:
        """The exit status and the output. Neither TOML file may change."""
        files = [self.project / "gleam.toml", self.project / "manifest.toml"]
        before = [path.read_bytes() if path.exists() else None for path in files]
        output = StringIO()
        with redirect_stdout(output), redirect_stderr(output):
            status = main([str(self.project), *options])
        after = [path.read_bytes() if path.exists() else None for path in files]
        self.assertEqual(after, before)
        return status, output.getvalue()

    def edit(self, name: str, old: str, new: str) -> None:
        path = self.project / name
        text = path.read_text()
        self.assertIn(old, text)
        path.write_text(text.replace(old, new))

    def test_accepts_matching_files(self) -> None:
        self.assertEqual(self.check()[0], 0)

    def test_accepts_the_other_spelling_of_the_dev_table(self) -> None:
        self.edit("gleam.toml", "[dev-dependencies]", "[dev_dependencies]")
        self.assertEqual(self.check()[0], 0)

    def test_names_a_requirement_that_the_manifest_lacks(self) -> None:
        self.edit("gleam.toml", "[dependencies]", '[dependencies]\nepsilon = ">= 1.0.0"')
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("epsilon", output)

    def test_names_a_requirement_that_gleam_toml_lacks(self) -> None:
        self.edit("gleam.toml", 'gamma = ">= 3.0.0 and < 4.0.0"', "")
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("gamma", output)

    def test_names_a_requirement_that_differs(self) -> None:
        self.edit("gleam.toml", ">= 1.0.0 and", ">= 1.0.1 and")
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("alpha", output)

    def test_refuses_a_missing_manifest(self) -> None:
        (self.project / "manifest.toml").unlink()
        self.assertEqual(self.check()[0], 2)

    def test_refuses_both_spellings_of_the_dev_table(self) -> None:
        self.edit("gleam.toml", "[dev-dependencies]", "[dev_dependencies]\n[dev-dependencies]")
        self.assertEqual(self.check()[0], 2)

    def test_names_a_package_whose_folder_is_missing(self) -> None:
        (self.packages / "beta").rmdir()
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("beta", output)
        self.assertIn("just sync", output)

    def test_names_a_package_fetched_at_another_version(self) -> None:
        self.edit("manifest.toml", "2.0.1", "2.0.2")
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("beta", output)
        self.assertIn("just sync", output)

    def test_names_a_needed_package_that_is_not_locked(self) -> None:
        self.edit("manifest.toml", '  { name = "delta", version = "4.0.1", requirements = [] },\n', "")
        status, output = self.check("--before-fetch")
        self.assertEqual(status, 1)
        self.assertIn("delta", output)

    def test_names_a_fetched_package_that_is_not_locked(self) -> None:
        self.edit("manifest.toml", '["delta"]', "[]")
        self.edit("manifest.toml", '  { name = "delta", version = "4.0.1", requirements = [] },\n', "")
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("delta", output)

    def test_asks_for_sync_when_nothing_is_fetched(self) -> None:
        (self.packages / "packages.toml").unlink()
        status, output = self.check()
        self.assertEqual(status, 1)
        self.assertIn("just sync", output)

    def test_before_a_fetch_checks_the_requirements_alone(self) -> None:
        (self.packages / "packages.toml").unlink()
        self.assertEqual(self.check("--before-fetch")[0], 0)
        self.edit("gleam.toml", ">= 1.0.0 and", ">= 1.0.1 and")
        self.assertEqual(self.check("--before-fetch")[0], 1)


if __name__ == "__main__":
    unittest.main()
