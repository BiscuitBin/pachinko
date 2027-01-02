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

# A small board, the pocket below it, and the map between them.
BOARD = """\
-- allium: 3

enum Fate { queued | idle }

value Shed {
    key: String
}

value Answer {
    fate: Fate
    shed: Shed?
}

contract PocketWork {
    publish: (key: String, number: Integer) -> Answer
    pull: (key: String) -> Answer

    @invariant SameAnswer
        -- The same call gives the same answer.
}

contract BoardPromises {
    @invariant NumbersRise
        -- Every number comes from next_position.
}

entity Board {
    next_position: Integer
    fate: Fate

    invariant NeverIdle {
        fate != Fate.idle
    }
}

rule PublishRecord {
    when: Publish(board, key)
    let offered = board.next_position
    let answer = PocketWork.publish(key, offered)
    requires: in_range(board.next_position)
    requires: answer.fate = Fate.queued
    ensures: board.next_position = board.next_position + 1
    ensures: Discarded(key: answer.shed.key, position: offered)
}

rule PullRecord {
    when: Pull(board, key)
    let answer = PocketWork.pull(key)
    let shed = answer?.shed
    requires: shed.key = key
    ensures: Pulled(fate: answer.fate)
}

surface PocketBoundary {
    contracts:
        demands PocketWork
        fulfils BoardPromises
}
"""

POCKET = """\
-- allium: 3

contract BoardPromises {
    @invariant NumbersRise
        -- Every number is above every number used.
}

rule PublishKeepsPlace {
    when: Publish(key, number)
    ensures: Published(key: key)
}

surface PocketAccess {
    contracts:
        demands BoardPromises
}
"""

LAYER_MAP = """\
| Board | Below |
| --- | --- |
| `PocketWork.publish` | `pocket.allium`: `PublishKeepsPlace`, `Published`; `record-queue.allium`: `Entry.id` |
| `PocketWork.pull`, `PocketWork.SameAnswer` | see also `BoardPromises.NumbersRise` |
| `BoardPromises.NumbersRise` | `PocketBoundary` keeps it |
"""


def write_board(root: Path) -> None:
    """Write the three specifications and the layer map that `check_board` reads."""
    write(root, "docs/specs/pachinko.allium", BOARD)
    write(root, "crates/pocket/specs/pocket.allium", POCKET)
    write(root, "crates/record-queue/specs/record-queue.allium", VALID_SHARED)
    write(root, "docs/reference/spec-layer-map.md", LAYER_MAP)


class CheckSpecsTests(unittest.TestCase):
    def test_real_docs_specs_passes(self) -> None:
        errors = check_specs.check_specs(
            REPO_ROOT / "docs" / "specs", display_root=REPO_ROOT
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
            REPO_ROOT / "docs" / "specs",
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
        self.assertIn("docs/specs/", groups, "the board's specification is also checked alone")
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
            write_board(root)
            (root / check_specs.BOARD).unlink()
            bad = subprocess.run(
                [sys.executable, "-B", str(REPO_ROOT / "scripts" / "check_specs.py")],
                cwd=root,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("no .allium specification files found", bad.stderr)
            self.assertIn("cannot check the board", bad.stderr)

    def test_sound_board_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            write_board(Path(td))
            self.assertEqual(check_specs.check_board(Path(td)), [])

    def test_board_faults_are_found(self) -> None:
        board, pocket, layer_map = check_specs.BOARD, check_specs.POCKET, check_specs.LAYER_MAP
        call = "PocketWork.publish(key, offered)"
        form = "write `let answer"
        late = "next_position is new here"
        cases = [
            ("use line", board, "enum Fate", 'use "./x.allium" as x\n\nenum Fate', "no 'use' line"),
            ("deferred line", board, "enum Fate", "deferred A.b\n\nenum Fate", "no 'deferred' line"),
            ("demands", board, "demands PocketWork", "demands Work", "no contract 'Work'"),
            ("demands abroad", board, "demands Pocket", "demands x/Pocket", "no contract 'PocketWork'"),
            ("fulfils", board, "fulfils Board", "fulfils Other", "no contract 'OtherPromises'"),
            ("no contract", board, "contract PocketWork", "contract Other", "needs operations"),
            ("no answer", board, "number: Integer) -> Answer", "number: Integer)", "needs operations"),
            ("operation", board, call, "PocketWork.send(key, offered)", form),
            ("arguments", board, call, "PocketWork.publish(key)", "publish takes 2 arguments"),
            ("one argument", board, "pull(key)", "pull(key, key)", "pull takes 1 arguments"),
            ("call in a guard", board, "answer.fate = Fate", "PocketWork.pull(key).fate = Fate", form),
            ("call in a branch", board, call, f"if key = null: {call} else: {call}", form),
            ("call in ensures", board, "answer.shed.key,", "PocketWork.pull(key),", form),
            ("call in an entity", board, "fate: Fate\n\n", "fate: PocketWork.pull(key)\n\n", form),
            (
                "call in a surface",
                board,
                "    contracts:\n",
                "    let peek = PocketWork.pull(key)\n    contracts:\n",
                form,
            ),
            ("field", board, "answer.fate = Fate", "answer.end = Fate", "Answer has no field 'end'"),
            ("nested field", board, "answer.shed.key", "answer.shed.name", "Shed has no field 'name'"),
            ("optional field", board, "answer?.shed", "answer?.shd", "Answer has no field 'shd'"),
            ("field of an alias", board, "shed.key = key", "shed.name = key", "Shed has no field 'name'"),
            ("enum value", board, "= Fate.queued", "= Fate.held", "Fate has no value 'held'"),
            ("enum in an entity", board, "!= Fate.idle", "!= Fate.held", "Fate has no value 'held'"),
            ("late argument", board, "position: offered", "position: board.next_position", late),
            (
                "late alias",
                board,
                "ensures: Discarded(",
                "ensures:\n        let n = board.next_position\n        Discarded(number: n, ",
                late,
            ),
            (
                "late condition",
                board,
                "ensures: Pulled(",
                "ensures: if board.next_position > 0: Pulled(",
                late,
            ),
            ("parse error", board, "rule PublishRecord {", "rule PublishRecord", "cannot check"),
            ("row without operation", layer_map, "| `PocketWork.publish` |", "| - |", "PocketWork.publish"),
            ("invariant without row", board, "@invariant SameAnswer", "@invariant New", "PocketWork.New"),
            ("demand without row", pocket, "demands BoardP", "demands P", "no row has Promises in its first"),
            ("named elsewhere only", layer_map, "| `BoardPromises", "| - `-` | `BoardPromises", "no row"),
            ("wrong file", layer_map, "`Entry.id`", "`PocketAccess`", "record-queue.allium does not"),
            ("unknown file", layer_map, "`pocket.a", "`other.a", "other.allium does not declare"),
            ("no colon", layer_map, "`pocket.allium`:", "`pocket.allium`", "write a citation as"),
            ("two spaces", layer_map, "`pocket.allium`:", "`pocket.allium`: ", "write a citation as"),
            ("word between", layer_map, "`pocket.allium`:", "`pocket.allium`: see", "write a citation as"),
            ("after and", layer_map, ", `Published`", " and `Entry`", "pocket.allium does not declare"),
            ("wrong owner", layer_map, "`Entry.id`", "`Entry.window_ttl`", "does not declare Entry.w"),
            ("three parts", layer_map, "`Entry.id`", "`Entry.id.x`", "does not declare Entry.id.x"),
            ("comment only", layer_map, "`PocketBoundary`", "`Every`", "no specification declares Every"),
        ]
        for label, path, old, new, expected in cases:
            with self.subTest(label), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                write_board(root)
                text = (root / path).read_text(encoding="utf-8")
                self.assertIn(old, text)
                write(root, path.as_posix(), text.replace(old, new, 1))
                errors = check_specs.check_board(root)
                self.assertTrue(any(expected in err for err in errors), errors)

    def test_board_fault_names_its_line(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_board(root)
            text = BOARD.replace("-- allium: 3", "-- allium: 3\n-- " + "é" * 99, 1).replace("answer.fate = ", "answer.end = ")
            write(root, "docs/specs/pachinko.allium", text)
            line = text[: text.index("answer.end")].count("\n") + 1
            self.assertEqual(
                check_specs.check_board(root),
                [f"docs/specs/pachinko.allium:{line}: Answer has no field 'end'"],
            )

    def test_parser_diagnostics_fail(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_board(root)
            write(root, "allium", "#!/bin/sh\necho '{\"module\": {}, \"diagnostics\": [\"odd\"]}'\n")
            (root / "allium").chmod(0o755)
            errors = check_specs.check_board(root, str(root / "allium"))
            self.assertTrue(any("odd" in err for err in errors), errors)

    def test_missing_board_input_fails(self) -> None:
        paths = (check_specs.BOARD, check_specs.POCKET, check_specs.RECORD_QUEUE, check_specs.LAYER_MAP)
        for path in paths:
            with self.subTest(path=path.as_posix()), tempfile.TemporaryDirectory() as td:
                root = Path(td)
                write_board(root)
                (root / path).unlink()
                errors = check_specs.check_board(root)
                # The board's own path stands before every message, so look after it.
                reasons = [err.partition(": cannot check ")[2] for err in errors]
                self.assertTrue(any(path.name in reason for reason in reasons), errors)

    def test_cross_directory_active_waiver_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            write_board(root)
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
            write_board(root)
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
