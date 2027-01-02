from __future__ import annotations

from pathlib import Path
import os, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[2]
WRAPPER = ROOT / "scripts/run_glinter.sh"


class RunGlinterTest(unittest.TestCase):
    def run_with(self, fake_gleam: str, include: str = '["src/"]') -> subprocess.CompletedProcess[str]:
        """Runs the wrapper with a shell script in the place of gleam."""
        with tempfile.TemporaryDirectory() as directory:
            fake = Path(directory) / "gleam"
            fake.write_text(f"#!/bin/sh\n{fake_gleam}\n")
            fake.chmod(0o755)
            (Path(directory) / "gleam.toml").write_text(f"[tools.glinter]\ninclude = {include}\n")
            (Path(directory) / "src").mkdir()
            return subprocess.run(
                ["sh", str(WRAPPER)],
                cwd=directory,
                env={**os.environ, "PATH": f"{directory}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
            )

    def test_a_clean_run_passes(self) -> None:
        result = self.run_with('echo "No issues found."')
        self.assertEqual((result.returncode, result.stdout), (0, "No issues found.\n"))

    def test_skipped_input_fails_although_glinter_passed(self) -> None:
        for prefix in ("Error", "Warning"):
            with self.subTest(prefix=prefix):
                result = self.run_with(f'echo "{prefix}: could not parse src/a.gleam" >&2')
                self.assertEqual(result.returncode, 1)
                self.assertIn("could not parse src/a.gleam", result.stderr)

    def test_a_folder_that_is_not_there_fails(self) -> None:
        for include in ('["src/", "srx/"]', "[]"):
            with self.subTest(include=include):
                result = self.run_with('echo "No issues found."', include)
                self.assertEqual(result.returncode, 1)
                self.assertIn("no such folder", result.stderr)

    def test_the_status_of_glinter_is_kept(self) -> None:
        for status in (1, 3):
            with self.subTest(status=status):
                result = self.run_with(f'echo "Error: broken" >&2; exit {status}')
                self.assertEqual(result.returncode, status)


if __name__ == "__main__":
    unittest.main()
