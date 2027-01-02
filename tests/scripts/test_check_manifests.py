"""Unit tests for `scripts/check_manifests.py`."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_manifests  # noqa: E402


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> None:
    write(root, "Cargo.toml", '[workspace]\nmembers = ["crates/*"]\n\n[workspace.dependencies]\n# Decision 0007 note.\nserde = "1.0.219"\n')
    write(root, "crates/libpachinko/Cargo.toml", '[package]\nname = "libpachinko"\nversion = "0.1.0"\n\n[dependencies]\nserde = { workspace = true }\n')
    write(root, "crates/pachinko/Cargo.toml", '[package]\nname = "pachinko"\nversion = "0.1.0"\n\n[dependencies]\nlibpachinko = { path = "../libpachinko", version = "0.1.0" }\n')


class CheckManifestsTests(unittest.TestCase):
    def test_passing_tree(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            self.assertEqual(check_manifests.check_repository(root), [])

    def test_notes_are_found_in_every_table_form(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            write(root, "crates/pachinko/Cargo.toml", '[dependencies]\nserde = { workspace = true }\n\n[target.\'cfg(target_os = "linux")\'.dependencies]\n# Note.\nserde = "1.0.219"\n\n[dev-dependencies]\n# Note.\ninsta.version = "1.43.0"\n\n# Note.\n[build-dependencies.cc]\nversion = "1.0.0"\n')
            self.assertEqual(check_manifests.check_repository(root), [])

    def test_pachinko_inherited_under_another_name(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            write(root, "Cargo.toml", '[workspace.dependencies]\nsvc = { package = "pachinko", path = "crates/pachinko", version = "0.1.0" }\n')
            write(root, "crates/libpachinko/Cargo.toml", "[dev-dependencies]\nsvc = { workspace = true }\n")
            errors = check_manifests.check_repository(root)
            self.assertTrue(any("must not depend on pachinko" in e for e in errors), errors)

    def test_failing_cases(self) -> None:
        cases = [
            ("operator-in-version", "Cargo.toml", '[workspace.dependencies]\n# Note.\nserde = "^1.0.219"\n', "bare 'x.y.z'"),
            ("short-version", "crates/pachinko/Cargo.toml", '[dependencies]\n# Note.\ntokio = "1.40"\n', "bare 'x.y.z'"),
            ("missing-note-workspace", "Cargo.toml", '[workspace.dependencies]\nserde = "1.0.219"\n', "rationale comment"),
            ("missing-note-crate", "crates/pachinko/Cargo.toml", '[dev-dependencies]\ninsta = "1.43.0"\n', "rationale comment"),
            ("blank-line-breaks-note", "Cargo.toml", '[workspace.dependencies]\n# Note.\n\nserde = "1.0.219"\n', "rationale comment"),
            ("libpachinko-depends-on-pachinko", "crates/libpachinko/Cargo.toml", '[dev-dependencies]\npachinko = { path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("libpachinko-renamed-pachinko", "crates/libpachinko/Cargo.toml", '[dev-dependencies]\nsvc = { package = "pachinko", path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("libpachinko-target-dep-pachinko", "crates/libpachinko/Cargo.toml", '[target.\'cfg(unix)\'.dev-dependencies]\npachinko = { path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("libpachinko-depends-on-record-queue-py", "crates/libpachinko/Cargo.toml", '[dependencies]\nrecord-queue-py = { path = "../record-queue-py", version = "0.1.0" }\n', "must not depend on record-queue-py"),
            ("pachinko-depends-on-record-queue-py", "crates/pachinko/Cargo.toml", '[dependencies]\nrecord-queue-py = { path = "../record-queue-py", version = "0.1.0" }\n', "must not depend on record-queue-py"),
            ("record-queue-depends-on-libpachinko", "crates/record-queue/Cargo.toml", '[dependencies]\nlibpachinko = { path = "../libpachinko", version = "0.1.0" }\n', "must not depend on libpachinko"),
            ("record-queue-depends-on-pachinko", "crates/record-queue/Cargo.toml", '[dev-dependencies]\npachinko = { path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("record-queue-depends-on-py", "crates/record-queue/Cargo.toml", '[dependencies]\nrecord-queue-py = { path = "../record-queue-py", version = "0.1.0" }\n', "must not depend on record-queue-py"),
            ("record-queue-py-depends-on-libpachinko", "crates/record-queue-py/Cargo.toml", '[dependencies]\nlibpachinko = { path = "../libpachinko", version = "0.1.0" }\n', "must not depend on libpachinko"),
            ("record-queue-depends-on-pocket", "crates/record-queue/Cargo.toml", '[dependencies]\npocket = { path = "../pocket", version = "0.1.0" }\n', "must not depend on pocket"),
            ("record-queue-py-depends-on-pocket", "crates/record-queue-py/Cargo.toml", '[dependencies]\npocket = { path = "../pocket", version = "0.1.0" }\n', "must not depend on pocket"),
            ("pocket-depends-on-libpachinko", "crates/pocket/Cargo.toml", '[dependencies]\nlibpachinko = { path = "../libpachinko", version = "0.1.0" }\n', "must not depend on libpachinko"),
            ("pocket-depends-on-pachinko", "crates/pocket/Cargo.toml", '[dependencies]\npachinko = { path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("pocket-depends-on-record-queue-py", "crates/pocket/Cargo.toml", '[dependencies]\nrecord-queue-py = { path = "../record-queue-py", version = "0.1.0" }\n', "must not depend on record-queue-py"),
            ("libpachinko-depends-on-libpachinko-py", "crates/libpachinko/Cargo.toml", '[dependencies]\nlibpachinko-py = { path = "../libpachinko-py", version = "0.1.0" }\n', "must not depend on libpachinko-py"),
            ("pachinko-depends-on-libpachinko-py", "crates/pachinko/Cargo.toml", '[dependencies]\nlibpachinko-py = { path = "../libpachinko-py", version = "0.1.0" }\n', "must not depend on libpachinko-py"),
            ("pocket-depends-on-libpachinko-py", "crates/pocket/Cargo.toml", '[dependencies]\nlibpachinko-py = { path = "../libpachinko-py", version = "0.1.0" }\n', "must not depend on libpachinko-py"),
            ("record-queue-depends-on-libpachinko-py", "crates/record-queue/Cargo.toml", '[dependencies]\nlibpachinko-py = { path = "../libpachinko-py", version = "0.1.0" }\n', "must not depend on libpachinko-py"),
            ("record-queue-py-depends-on-libpachinko-py", "crates/record-queue-py/Cargo.toml", '[dependencies]\nlibpachinko-py = { path = "../libpachinko-py", version = "0.1.0" }\n', "must not depend on libpachinko-py"),
            ("libpachinko-py-depends-on-pachinko", "crates/libpachinko-py/Cargo.toml", '[dependencies]\npachinko = { path = "../pachinko", version = "0.1.0" }\n', "must not depend on pachinko"),
            ("libpachinko-py-depends-on-record-queue-py", "crates/libpachinko-py/Cargo.toml", '[dependencies]\nrecord-queue-py = { path = "../record-queue-py", version = "0.1.0" }\n', "must not depend on record-queue-py"),
            ("note-on-another-target", "crates/pachinko/Cargo.toml", '[target.\'cfg(unix)\'.dependencies]\n# Note.\nnix = "1.0.0"\n\n[target.\'cfg(windows)\'.dependencies]\nnix = "1.0.0"\n', "rationale comment"),
        ]
        for label, rel, content, expected in cases:
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    make_repo(root)
                    write(root, rel, content)
                    errors = check_manifests.check_repository(root)
                    self.assertTrue(any(expected in e for e in errors), f"{label}: {errors}")

    def test_lint_mirror_check(self) -> None:
        ws_lints = (
            '[workspace]\nmembers = ["crates/*"]\n\n'
            '[workspace.lints.rust]\nunsafe_code = "forbid"\nmissing_docs = "warn"\n'
        )
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root, "Cargo.toml", ws_lints)
            write(root, "crates/record-queue/Cargo.toml", '[package]\nname = "record-queue"\nversion = "0.1.0"\n\n[lints]\nworkspace = true\n')
            bindings = ("libpachinko-py", "record-queue-py")
            mirrored = '[lints.rust]\nunsafe_code = "deny"\nmissing_docs = "warn"\n'
            for crate in bindings:
                write(root, f"crates/{crate}/Cargo.toml", mirrored)
            self.assertEqual(check_manifests.check_repository(root), [])

            for crate in bindings:
                with self.subTest(crate):
                    manifest = f"crates/{crate}/Cargo.toml"
                    write(root, manifest, '[lints.rust]\nunsafe_code = "deny"\n')
                    errors = check_manifests.check_repository(root)
                    self.assertEqual(len(errors), 1, errors)
                    self.assertIn(f"{manifest}: [lints.rust].missing_docs", errors[0])
                    write(root, manifest, mirrored)

            write(
                root,
                "crates/record-queue/Cargo.toml",
                '[package]\nname = "record-queue"\nversion = "0.1.0"\n\n'
                '[lints.rust]\nunsafe_code = "deny"\nmissing_docs = "warn"\n',
            )
            errors = check_manifests.check_repository(root)
            self.assertTrue(any("record-queue must inherit" in e for e in errors), errors)


if __name__ == "__main__":
    unittest.main()
