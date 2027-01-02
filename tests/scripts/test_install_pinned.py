from __future__ import annotations

from pathlib import Path
import hashlib, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/install_pinned.sh"
PROGRAM = b"#!/bin/sh\necho hello\n"


class InstallPinnedTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.release = self.root / "release"
        self.release.write_bytes(PROGRAM)
        self.tool = self.root / "bin/tool"
        self.pins = self.root / "pins.txt"
        self.pin(PROGRAM)

    def pin(self, content: bytes, rest: str = "") -> None:
        sha256 = hashlib.sha256(content).hexdigest()
        self.pins.write_text(f"# A comment.\n\ntool 1.0 {sha256} file://{self.release}{rest}\n")

    def run_script(self, *flags: str) -> tuple[int, str]:
        command = ["sh", str(SCRIPT), *flags, str(self.pins), str(self.tool.parent)]
        result = subprocess.run(command, capture_output=True, text=True)
        return result.returncode, result.stderr

    def test_installs_a_program_that_runs(self) -> None:
        self.assertEqual(self.run_script(), (0, ""))
        self.assertEqual(subprocess.check_output([self.tool]), b"hello\n")
        self.assertEqual(self.run_script("--check"), (0, ""))

    def test_does_not_download_again(self) -> None:
        self.run_script()
        self.release.unlink()
        self.assertEqual(self.run_script(), (0, ""))

    def test_refuses_another_file_and_keeps_the_old_program(self) -> None:
        self.run_script()
        self.pin(b"version 2")
        status, errors = self.run_script()
        self.assertEqual(status, 1)
        self.assertIn("not installed", errors)
        self.assertEqual(self.tool.read_bytes(), PROGRAM)
        self.assertEqual(list(self.tool.parent.iterdir()), [self.tool])

    def test_replaces_a_changed_program(self) -> None:
        self.run_script()
        self.tool.write_bytes(b"changed")
        self.assertEqual(self.run_script(), (0, ""))
        self.assertEqual(self.tool.read_bytes(), PROGRAM)

    def test_the_check_refuses_a_missing_or_changed_program(self) -> None:
        status, errors = self.run_script("--check")
        self.assertEqual(status, 1)
        self.assertIn("just install-tools", errors)
        self.assertFalse(self.tool.exists())
        self.run_script()
        self.tool.chmod(0o644)
        self.assertEqual(self.run_script("--check")[0], 1)
        self.tool.write_bytes(b"changed")
        self.tool.chmod(0o755)
        self.assertEqual(self.run_script("--check")[0], 1)
        self.assertEqual(self.tool.read_bytes(), b"changed")

    def test_goes_on_after_a_program_that_is_there(self) -> None:
        self.run_script()
        line = self.pins.read_text().splitlines()[-1]
        self.pins.write_text(f"{line}\n{line.replace('tool', 'other', 1)}\n")
        self.assertEqual(self.run_script(), (0, ""))
        self.assertEqual((self.tool.parent / "other").read_bytes(), PROGRAM)

    def test_leaves_nothing_behind_after_a_failed_download(self) -> None:
        self.release.unlink()
        self.assertNotEqual(self.run_script()[0], 0)
        self.assertEqual(list(self.tool.parent.iterdir()), [])

    def test_refuses_an_address_without_encryption(self) -> None:
        self.pins.write_text(self.pins.read_text().replace("file://", "http://localhost:1"))
        status, errors = self.run_script()
        self.assertNotEqual(status, 0)
        self.assertIn("rotocol", errors)

    def test_refuses_a_folder_in_the_place_of_the_program(self) -> None:
        self.tool.mkdir(parents=True)
        self.assertEqual(self.run_script()[0], 1)
        self.assertEqual(list(self.tool.iterdir()), [])

    def test_reads_a_last_line_without_a_line_break(self) -> None:
        self.pins.write_text(self.pins.read_text().rstrip("\n"))
        self.assertEqual(self.run_script(), (0, ""))
        self.assertTrue(self.tool.exists())

    def test_refuses_a_line_of_another_form(self) -> None:
        self.pin(PROGRAM, rest=" more")
        self.assertEqual(self.run_script()[0], 1)
        self.pins.write_text("tool 1.0 0000\n")
        self.assertEqual(self.run_script()[0], 1)
        self.assertFalse(self.tool.exists())


if __name__ == "__main__":
    unittest.main()
