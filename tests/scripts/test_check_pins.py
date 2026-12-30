"""Unit tests for `scripts/check_pins.py`."""

from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_pins  # noqa: E402

SHA = "a" * 40


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> None:
    write(
        root,
        ".pre-commit-config.yaml",
        f"repos:\n  - repo: https://github.com/lycheeverse/lychee\n    rev: {SHA} # lychee-v0.24.2\n"
        "    hooks:\n      - id: lychee\n        args: [LYCHEE_VERSION=0.24.2]\n"
        "      - id: lychee\n        args: [LYCHEE_VERSION=0.24.2]\n",
    )
    write(root, ".pre-commit-fix.yaml", f"repos:\n  - repo: https://github.com/example/hook\n    rev: {SHA} # v1.0.0\n")
    write(root, ".github/workflows/ci.yml", f"steps:\n  - uses: actions/checkout@{SHA} # v7.0.1\n  - uses: ./.github/actions/setup\n")
    write(root, ".github/actions/setup/action.yml", f"steps:\n  - uses: prefix-dev/setup-pixi@{SHA} # v0.11.2\n    with:\n      pixi-version: v0.83.0\n")
    write(root, "pyproject.toml", '[tool.pixi.workspace]\nrequires-pixi = ">=0.83.0"\n[tool.pixi.dependencies]\ncargo-nextest = "==0.9.150"\n')
    write(root, ".config/nextest.toml", 'nextest-version = "0.9.150"\n')


class CheckPinsTests(unittest.TestCase):
    def test_passing_tree(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            self.assertEqual(check_pins.check_repository(root), [])

    def test_pixi_above_floor_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            write(root, ".github/actions/setup/action.yml", f"steps:\n  - uses: prefix-dev/setup-pixi@{SHA} # v0.11.2\n    with:\n      pixi-version: v0.84.0\n")
            self.assertEqual(check_pins.check_repository(root), [])

    def test_quoted_action_passes(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            make_repo(root)
            write(root, ".github/workflows/ci.yml", f'steps:\n  - uses: "actions/checkout@{SHA}" # v7.0.1\n')
            self.assertEqual(check_pins.check_repository(root), [])

    def test_failing_cases(self) -> None:
        cases = [
            ("lychee-mismatch", ".pre-commit-config.yaml", f"repos:\n  - repo: https://github.com/lycheeverse/lychee\n    rev: {SHA} # lychee-v0.24.2\n    hooks:\n      - id: lychee\n        args: [LYCHEE_VERSION=0.24.2]\n      - id: lychee\n        args: [LYCHEE_VERSION=0.23.0]\n", "disagrees with lychee rev"),
            ("unpinned-hook-rev", ".pre-commit-fix.yaml", "repos:\n  - repo: https://github.com/example/hook\n    rev: v1.0.0\n", "40-hex SHA"),
            ("missing-rev-comment", ".pre-commit-fix.yaml", f"repos:\n  - repo: https://github.com/example/hook\n    rev: {SHA}\n", "40-hex SHA"),
            ("unpinned-action", ".github/workflows/ci.yml", "steps:\n  - uses: actions/checkout@v7\n", "40-hex SHA"),
            ("unpinned-action-in-flow-form", ".github/workflows/ci.yml", "steps:\n  - { uses: actions/checkout@v7 }\n", "40-hex SHA"),
            ("two-revs-for-one-hook", ".pre-commit-fix.yaml", f"repos:\n  - repo: https://github.com/lycheeverse/lychee\n    rev: {'b' * 40} # lychee-v0.23.0\n", "use one rev"),
            ("missing-action-comment", ".github/workflows/ci.yml", f"steps:\n  - uses: actions/checkout@{SHA}\n", "40-hex SHA"),
            ("pixi-below-floor", ".github/actions/setup/action.yml", f"steps:\n  - uses: prefix-dev/setup-pixi@{SHA} # v0.11.2\n    with:\n      pixi-version: v0.82.0\n", "below pyproject.toml requires-pixi"),
            ("nextest-mismatch", ".config/nextest.toml", 'nextest-version = "0.9.149"\n', "must equal pyproject.toml cargo-nextest"),
        ]
        for label, rel, content, expected in cases:
            with self.subTest(label):
                with tempfile.TemporaryDirectory() as td:
                    root = Path(td)
                    make_repo(root)
                    write(root, rel, content)
                    errors = check_pins.check_repository(root)
                    self.assertTrue(any(expected in e for e in errors), f"{label}: {errors}")


if __name__ == "__main__":
    unittest.main()
