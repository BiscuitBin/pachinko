"""Unit tests for `scripts/check_gleam_spec_coverage.py`."""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

from check_gleam_spec_coverage import check  # noqa: E402

SPEC = """\
-- allium: 3

contract Work {
    take: (count: Integer) -> Integer

    @invariant TakeResult
        -- A rule RefuseNothing named here is no rule.
}

entity Box {
    count: Integer

    invariant NeverNegative {
        count >= 0
    }
}

rule Open {
    when: Open(box: Box)
    ensures: box.count = 0
}

invariant AllBoxesClosed {
    for b in Boxes:
        b.count >= 0
}

surface Counter {
    provides:
        Open(box)

    @guarantee OpensOnce
        -- Once.
}
"""
GLEAM_TESTS = """\
pub fn opens_test() -> Nil {
  Nil
}

// pub fn commented_out_test() -> Nil {

fn private_test() -> Nil {
  Nil
}

pub fn takes_an_argument_test(x: Int) -> Nil {
  Nil
}
"""
RUNNER = "import sys\nassert sys.argv[1:] == ['--list']\nprint('Life.test_opens')\n"
NAMES = ("Open", "AllBoxesClosed", "NeverNegative", "Work.TakeResult", "OpensOnce")
GOOD = "`box_test.opens_test`, `Life.test_opens`"


def table(rows: dict[str, str]) -> str:
    lines = ["# Coverage", "", "| Name | Tests | Note |", "| --- | --- | --- |"]
    return "\n".join(lines + [f"| `{name}` | {tests} | |" for name, tests in rows.items()]) + "\n"


class CheckGleamSpecCoverageTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.write("docs/specs/pachinko.allium", SPEC)
        self.write("gleam/test/demo/box_test.gleam", GLEAM_TESTS)
        self.write("gleam/blackbox/run.py", RUNNER)
        self.write("gleam/SPEC_COVERAGE.md", table(dict.fromkeys(NAMES, GOOD)))

    def write(self, path: str, text: str) -> None:
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_text(text, encoding="utf-8")

    def assert_error(self, *words: str) -> None:
        errors = check(self.root)
        self.assertTrue(any(all(word in error for word in words) for error in errors), errors)

    def with_row(self, name: str, tests: str) -> None:
        self.write("gleam/SPEC_COVERAGE.md", table(dict.fromkeys(NAMES, GOOD) | {name: tests}))

    def test_a_complete_table_passes(self) -> None:
        self.assertEqual(check(self.root), [])

    def test_each_kind_of_name_must_have_a_row(self) -> None:
        for name in NAMES:
            with self.subTest(name):
                rest = [other for other in NAMES if other != name]
                self.write("gleam/SPEC_COVERAGE.md", table(dict.fromkeys(rest, GOOD)))
                self.assert_error(name, "has no row")

    def test_a_name_that_the_specification_does_not_have(self) -> None:
        for name in ("RefuseNothing", "TakeResult", "opensonce", "Box"):
            with self.subTest(name):
                self.with_row(name, GOOD)
                self.assert_error(name, "is not in")

    def test_a_name_with_two_rows(self) -> None:
        self.write("gleam/SPEC_COVERAGE.md", table(dict.fromkeys(NAMES, GOOD)) + f"| `Open` | {GOOD} | |\n")
        self.assert_error("Open", "two rows")

    def test_a_row_must_cite_tests_and_nothing_else(self) -> None:
        for tests in ("", "none", "`box_test.opens_test` and more", "box_test.opens_test"):
            with self.subTest(tests):
                self.with_row("Open", tests)
                self.assert_error("Open", "cites no test")

    def test_a_row_without_backticks_around_its_name(self) -> None:
        good = table(dict.fromkeys(NAMES, GOOD))
        for row in (f"| Closed | {GOOD} | |", f"|`Closed`| {GOOD} | |", "| `Closed` |"):
            with self.subTest(row):
                self.write("gleam/SPEC_COVERAGE.md", f"{good}{row}\n")
                self.assert_error("Closed", "is not a row like")

    def test_a_cited_test_must_be_one_that_runs(self) -> None:
        for cited in (
            "box_test.closes_test",
            "other_test.opens_test",
            "box_test.commented_out_test",
            "box_test.private_test",
            "box_test.takes_an_argument_test",
            "Life.test_closes",
            "test_opens",
        ):
            with self.subTest(cited):
                self.with_row("Open", f"`box_test.opens_test`, `{cited}`")
                self.assert_error(cited, "does not run")

    def test_nothing_to_compare_is_no_pass(self) -> None:
        for path, text, words in (
            ("gleam/SPEC_COVERAGE.md", "# Coverage\n", "no row"),
            ("docs/specs/pachinko.allium", "-- allium: 3\n", "no name"),
            ("gleam/test/demo/box_test.gleam", "", "no Gleam test"),
            ("gleam/blackbox/run.py", "", "no black-box test"),
            ("gleam/blackbox/run.py", "raise SystemExit(1)\n", "--list"),
        ):
            with self.subTest(path, text=text):
                before = (self.root / path).read_text(encoding="utf-8")
                self.write(path, text)
                self.assert_error(words)
                self.write(path, before)


if __name__ == "__main__":
    unittest.main()
