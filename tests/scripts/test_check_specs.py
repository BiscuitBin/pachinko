"""Unit tests for `scripts/check_specs.py`."""

from __future__ import annotations

import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_specs  # noqa: E402


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


VALID_SHARED = """\
-- allium: 3

config {
    window_ttl: Duration = 5.minutes
}

entity Entry {
    id: String
}
"""

VALID_MAIN = """\
-- allium: 3

use "./shared.allium" as shared

config {
    limit: Integer = 3
    derived_window: Duration = shared/config.window_ttl
}

-- Synthetic fixture entity is intentionally unreferenced by any rule.
-- allium-ignore allium.entity.unused
entity Bucket {
    entry: shared/Entry
    count: Integer
    note: String

    invariant WithinLimit {
        count <= config.limit
    }

    invariant NoteAllowed {
        -- config.comment_typo and shared/config.comment_typo are ignored here.
        note != "config.string_typo and shared/config.string_typo"
    }
}
"""


class CheckSpecsTests(unittest.TestCase):
    def test_real_docs_specs_passes(self) -> None:
        gate_set = (
            REPO_ROOT / "docs" / "specs",
            REPO_ROOT / "crates" / "pocket" / "specs",
            REPO_ROOT / "crates" / "record-queue" / "specs",
        )
        for specs_dir in gate_set:
            with self.subTest(specs_dir=specs_dir.relative_to(REPO_ROOT).as_posix()):
                errors = check_specs.check_specs(
                    specs_dir, display_root=REPO_ROOT, gate_set=gate_set
                )
                self.assertEqual(errors, [])

    def test_real_record_queue_specs_passes(self) -> None:
        gate_set = (
            REPO_ROOT / "crates" / "record-queue" / "specs",
            REPO_ROOT / "crates" / "record-queue-py" / "specs",
        )
        for specs_dir in gate_set:
            with self.subTest(specs_dir=specs_dir.relative_to(REPO_ROOT).as_posix()):
                errors = check_specs.check_specs(
                    specs_dir, display_root=REPO_ROOT, gate_set=gate_set
                )
                self.assertEqual(errors, [])

    def test_real_libpachinko_py_specs_passes(self) -> None:
        gate_set = (
            REPO_ROOT / "crates" / "record-queue" / "specs",
            REPO_ROOT / "crates" / "pocket" / "specs",
            REPO_ROOT / "crates" / "libpachinko-py" / "specs",
        )
        for specs_dir in gate_set:
            with self.subTest(specs_dir=specs_dir.relative_to(REPO_ROOT).as_posix()):
                errors = check_specs.check_specs(
                    specs_dir, display_root=REPO_ROOT, gate_set=gate_set
                )
                self.assertEqual(errors, [])

    def test_spec_groups_match_the_gate_calls(self) -> None:
        justfile = (REPO_ROOT / "Justfile").read_text(encoding="utf-8")
        calls = re.findall(r"alliumpy gate .*\\\n(.*)", justfile)
        groups = [" ".join(f"{d.as_posix()}/" for d in group) for group in check_specs.SPEC_GROUPS]
        self.assertEqual(groups, [folders.strip() for folders in calls])
        on_disk = {REPO_ROOT / "docs" / "specs", *REPO_ROOT.glob("crates/*/specs")}
        self.assertEqual({REPO_ROOT / d for group in check_specs.SPEC_GROUPS for d in group}, on_disk)

    def test_valid_spec_tree_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root, "shared.allium", VALID_SHARED)
            write(root, "main.allium", VALID_MAIN)
            self.assertEqual(check_specs.check_specs(root), [])

    def test_two_code_active_waiver_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(
                root,
                "two.allium",
                "-- allium: 3\n"
                "-- Both warnings fire on this unused external entity.\n"
                "-- allium-ignore allium.entity.unused, allium.externalEntity.missingSourceHint\n"
                "external entity Caller {\n"
                "    id: String\n"
                "}\n",
            )
            self.assertEqual(check_specs.check_specs(root), [])

    def test_non_config_prefixes_and_backticks_pass(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(
                root,
                "prefixes.allium",
                "-- allium: 3\n"
                "entity Holder {\n"
                "    my_config: String\n"
                "    kind: `config.literal` | plain\n"
                "    invariant IgnoreNonConfig {\n"
                "        kind = `config.literal`\n"
                "    }\n"
                "}\n",
            )
            self.assertEqual(check_specs.check_specs(root), [])

    def test_failing_cases(self) -> None:
        cases = [
            (
                "stale-single-waiver",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- Stale waiver on an ordinary entity.\n"
                        "-- allium-ignore allium.reference.unknownName\n"
                        "entity Item {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "stale waiver for 'allium.reference.unknownName'",
            ),
            (
                "two-code-waiver-one-stale",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- First code is active and second code is stale.\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint, allium.reference.unknownName\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "stale waiver for 'allium.reference.unknownName'",
            ),
            (
                "waiver-missing-reason-blank-line",
                {
                    "spec.allium": (
                        "-- allium: 3\n\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "preceded by a comment explaining the reason",
            ),
            (
                "waiver-missing-reason-code-line",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "entity Marker { id: String }\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "preceded by a comment explaining the reason",
            ),
            (
                "waiver-missing-reason-bare-comment",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "--\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "preceded by a comment explaining the reason",
            ),
            (
                "waiver-missing-reason-pragma",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "preceded by a comment explaining the reason",
            ),
            (
                "malformed-waiver-trailing-prose",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- Reason.\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint because\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "malformed allium-ignore directive",
            ),
            (
                "malformed-waiver-inline",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "external entity Caller { -- allium-ignore allium.externalEntity.missingSourceHint\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "malformed allium-ignore directive",
            ),
            (
                "malformed-waiver-no-code",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- Reason.\n"
                        "-- allium-ignore\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "malformed allium-ignore directive",
            ),
            (
                "duplicate-waiver-code",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "-- Reason.\n"
                        "-- allium-ignore allium.externalEntity.missingSourceHint, allium.externalEntity.missingSourceHint\n"
                        "external entity Caller {\n"
                        "    id: String\n"
                        "}\n"
                    )
                },
                "duplicate code 'allium.externalEntity.missingSourceHint'",
            ),
            (
                "config-typo-in-entity-invariant",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "config {\n"
                        "    limit: Integer = 3\n"
                        "}\n"
                        "entity Bucket {\n"
                        "    count: Integer\n"
                        "    invariant WithinLimit {\n"
                        "        count <= config.missing_limit\n"
                        "    }\n"
                        "}\n"
                    )
                },
                "unknown config field 'config.missing_limit'",
            ),
            (
                "config-typo-without-config-block",
                {
                    "spec.allium": (
                        "-- allium: 3\n"
                        "entity Bucket {\n"
                        "    count: Integer\n"
                        "    invariant WithinLimit {\n"
                        "        count <= config.missing_limit\n"
                        "    }\n"
                        "}\n"
                    )
                },
                "unknown config field 'config.missing_limit'",
            ),
            (
                "alias-config-typo",
                {
                    "shared.allium": VALID_SHARED,
                    "main.allium": (
                        "-- allium: 3\n"
                        'use "./shared.allium" as shared\n'
                        "config {\n"
                        "    derived: Duration = shared/config.missing_window\n"
                        "}\n"
                    ),
                },
                "unknown config field 'shared/config.missing_window'",
            ),
            (
                "undeclared-alias",
                {
                    "main.allium": (
                        "-- allium: 3\n"
                        "config {\n"
                        "    derived: Duration = unknown/config.window_ttl\n"
                        "}\n"
                    )
                },
                "undeclared alias 'unknown'",
            ),
            (
                "unresolvable-alias-import",
                {
                    "main.allium": (
                        "-- allium: 3\n"
                        'use "./missing.allium" as missing\n'
                        "config {\n"
                        "    derived: Duration = missing/config.window_ttl\n"
                        "}\n"
                    )
                },
                "cannot model './missing.allium'",
            ),
            (
                "parse-error",
                {"broken.allium": "-- allium: 3\nentity Broken {\n"},
                "cannot model specification",
            ),
        ]
        for label, files, expected in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                for rel, content in files.items():
                    write(root, rel, content)
                errors = check_specs.check_specs(root)
                self.assertTrue(
                    any(expected in err for err in errors),
                    f"{label}: expected {expected!r} in {errors}",
                )
                if label == "two-code-waiver-one-stale":
                    self.assertFalse(
                        any("missingSourceHint" in err for err in errors),
                        f"{label}: active code wrongly flagged in {errors}",
                    )

    def test_empty_and_missing_directory_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            empty = Path(td) / "empty"
            empty.mkdir()
            errors = check_specs.check_specs(empty)
            self.assertTrue(
                any("no .allium specification files found" in err for err in errors),
                errors,
            )
            missing = Path(td) / "missing"
            missing_errors = check_specs.check_specs(missing)
            self.assertTrue(
                any("does not exist" in err for err in missing_errors),
                missing_errors,
            )

    def test_unreadable_file_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bad = root / "bad.allium"
            bad.write_bytes(b"\xff\xfeinvalid")
            errors = check_specs.check_specs(root)
            self.assertTrue(
                any("cannot read specification" in err for err in errors),
                errors,
            )

    def test_cli_exit_codes(self) -> None:
        ok = subprocess.run(
            [sys.executable, "-B", str(REPO_ROOT / "scripts" / "check_specs.py")],
            cwd=REPO_ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertIn("check-specs:", ok.stdout)

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "docs" / "specs").mkdir(parents=True)
            bad = subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "scripts" / "check_specs.py")],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("no .allium specification files found", bad.stderr)

    def test_cross_directory_active_waiver_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root, "docs/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/pocket/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/libpachinko-py/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/record-queue/specs/core.allium", VALID_SHARED)
            write(
                root,
                "crates/record-queue-py/specs/wrapper.allium",
                "-- allium: 3\n"
                'use "../../record-queue/specs/core.allium" as core\n'
                "-- Synthetic unused entity testing a cross-module waiver.\n"
                "-- allium-ignore allium.entity.unused\n"
                "entity Wrapper {\n"
                "    -- Active cross-module diagnostic only reported when core resolves.\n"
                "    -- allium-ignore allium.field.unused, allium.reference.unknownName\n"
                "    x: core/MissingType\n"
                "}\n",
            )
            res = subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "scripts" / "check_specs.py")],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 0, res.stderr)

    def test_cross_directory_stale_unresolved_path_waiver_fails(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write(root, "docs/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/pocket/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/libpachinko-py/specs/ok.allium", "-- allium: 3\n")
            write(root, "crates/record-queue/specs/core.allium", VALID_SHARED)
            write(
                root,
                "crates/record-queue-py/specs/wrapper.allium",
                "-- allium: 3\n"
                "-- Stale waiver: relative import resolves in the gate set.\n"
                "-- allium-ignore allium.use.unresolvedPath\n"
                'use "../../record-queue/specs/core.allium" as core\n'
                "-- Unused entity keeps wrapper non-empty.\n"
                "-- allium-ignore allium.entity.unused\n"
                "entity Wrapper {\n"
                "    -- Unused field referencing core/Entry.\n"
                "    -- allium-ignore allium.field.unused\n"
                "    e: core/Entry\n"
                "}\n",
            )
            res = subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "scripts" / "check_specs.py")],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(res.returncode, 1)
            self.assertIn("stale waiver for 'allium.use.unresolvedPath'", res.stderr)


if __name__ == "__main__":
    unittest.main()
