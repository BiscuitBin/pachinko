"""Check gleam/SPEC_COVERAGE.md against the specification and the Gleam tests.

Each rule, guarantee and invariant of docs/specs/pachinko.allium has one row, and each
row cites only tests that run: public `_test` functions under gleam/test/, as gleeunit
finds them, and what gleam/blackbox/run.py lists. Whether a cited test shows the rule is
for a reader to judge.
"""

from __future__ import annotations

import re
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from check_specs import find_allium, parse_spec

SPEC = Path("docs/specs/pachinko.allium")
TABLE = Path("gleam/SPEC_COVERAGE.md")
GLEAM_TESTS = Path("gleam/test")
RUNNER = Path("gleam/blackbox/run.py")

HEAD_RE = re.compile(r"^\| (Name|---) \|")
ROW_RE = re.compile(r"^\| `([^`]+)` \|([^|]*)\|")
CITED_RE = re.compile(r"`([^`]+)`")
CELL_RE = re.compile(r" `[^`]+`(, `[^`]+`)* ")
GLEAM_TEST_RE = re.compile(r"^pub fn (\w+_test)\(\)", re.MULTILINE)


def spec_names(module: dict[str, Any]) -> Iterator[str]:
    """Each rule, guarantee and invariant. One of a contract is `Contract.Name`."""
    for declaration in module["declarations"]:
        if "Invariant" in declaration:
            yield declaration["Invariant"]["name"]["name"]
        block = declaration.get("Block", {})
        if block.get("kind") == "Rule":
            yield block["name"]["name"]
        for item in block.get("items", []):
            inner = item["kind"]
            if "InvariantBlock" in inner:
                yield inner["InvariantBlock"]["name"]["name"]
            note = inner.get("Annotation", {})
            if note.get("kind") == "Guarantee":
                yield note["name"]["name"]
            elif note.get("kind") == "Invariant":
                yield f"{block['name']['name']}.{note['name']['name']}"


def gleam_tests(folder: Path) -> set[str]:
    return {
        f"{path.stem}.{name}"
        for path in folder.rglob("*.gleam")
        for name in GLEAM_TEST_RE.findall(path.read_text(encoding="utf-8"))
    }


def blackbox_tests(runner: Path) -> set[str]:
    command = [sys.executable, "-B", str(runner), "--list"]
    listed = subprocess.run(command, check=True, capture_output=True, text=True)
    return set(listed.stdout.split())


def check(root: Path) -> list[str]:
    """Every difference, in words."""
    allium = find_allium()
    if allium is None:
        return ["the `allium` command is missing; run `just initialize`"]
    try:
        names = list(spec_names(parse_spec(root / SPEC, allium)))
        in_gleam = gleam_tests(root / GLEAM_TESTS)
        in_blackbox = blackbox_tests(root / RUNNER)
        lines = (root / TABLE).read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        return [str(error)]
    rows = [(number, *row.groups()) for number, line in enumerate(lines, 1) if (row := ROW_RE.match(line))]
    errors = [
        f"found {what}"
        for what, found in (
            (f"no name in {SPEC}", names),
            (f"no row in {TABLE}", rows),
            (f"no Gleam test in {GLEAM_TESTS}", in_gleam),
            (f"no black-box test through {RUNNER} --list", in_blackbox),
        )
        if not found
    ]
    errors += [
        f"{TABLE}:{number}: {line} is not a row like | `Name` | `a_test`, `another` | |"
        for number, line in enumerate(lines, 1)
        if line.lstrip().startswith("|") and not ROW_RE.match(line) and not HEAD_RE.match(line)
    ]
    seen: set[str] = set()
    for number, name, cell in rows:
        where = f"{TABLE}:{number}: {name}"
        if name not in names:
            errors.append(f"{where} is not in {SPEC}")
        if name in seen:
            errors.append(f"{where} has two rows")
        seen.add(name)
        if not CELL_RE.fullmatch(cell):
            errors.append(f"{where} cites no test, or more than a list of tests")
        errors += [
            f"{where}: {cited} is no test, or does not run"
            for cited in CITED_RE.findall(cell)
            if cited not in in_gleam | in_blackbox
        ]
    return errors + [f"{TABLE}: {name} has no row" for name in names if name not in seen]


def main() -> int:
    errors = check(Path(__file__).resolve().parents[1])
    for error in errors:
        print(error, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
