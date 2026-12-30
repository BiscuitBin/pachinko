"""Unit tests for the doc-example rule in `scripts/check_public_api.py`.

The fixture crate proves the other rules; this one reads Markdown by hand.
"""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))

from check_public_api import has_asserting_doc_example  # noqa: E402


class DocExampleTests(unittest.TestCase):
    def test_examples(self) -> None:
        cases = [
            ("rust fence", "```\nassert!(true);\n```", True),
            ("tilde fence", "~~~rust\nassert_eq!(1, 1);\n~~~", True),
            ("after a text fence", "```text\nx\n```\n\n```\nassert!(true);\n```", True),
            ("prose after a text fence", "```text\nx\n```\nassert!(true)", False),
            ("commented out", "```\n// assert!(true);\n```", False),
            ("not run", "```no_run\nassert!(true);\n```", False),
            ("no docs", None, False),
        ]
        for label, docs, expected in cases:
            with self.subTest(label):
                self.assertIs(has_asserting_doc_example(docs), expected)


if __name__ == "__main__":
    unittest.main()
