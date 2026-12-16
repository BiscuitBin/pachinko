"""Unit tests for the verify-quint guard in scripts/shell_fences.py.

Run explicitly through `just test-ci-changes` as:
    python -B -m unittest scripts/tests/test_shell_fences.py

Standard library only. Uses a temporary stub `shellcheck` on PATH so the CLI
path runs offline without depending on prek's hook virtualenv.
"""

from __future__ import annotations

import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "shell_fences.py"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import shell_fences  # noqa: E402


def make_ticket(body: str, status: str = "todo") -> str:
    return (
        "---\n"
        "id: T99\n"
        'title: "Test ticket"\n'
        f"status: {status}\n"
        "---\n\n"
        "# T99: Test ticket\n\n"
        f"{body}\n"
    )


def make_stub_shellcheck(directory: Path) -> Path:
    stub = directory / "shellcheck"
    stub.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    return stub


def run_shell_fences(
    stub_dir: Path,
    *paths: Path,
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = f"{stub_dir}:{env.get('PATH', '')}"
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), *(str(p) for p in paths)],
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


class VerifyQuintGuardTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.stub_dir = self.tmp / "bin"
        self.stub_dir.mkdir()
        make_stub_shellcheck(self.stub_dir)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def write_doc(self, name: str, content: str) -> Path:
        path = self.tmp / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_canonical_one_line_conditionals_pass(self) -> None:
        good_lines = (
            'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi',
            'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"',
            'if v=$(just quint-needed tree HEAD) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"',
            'if v=$(just quint-needed branch "${T70_BASE:?}") && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "verify-quint: exit $rc"',
            'if v=$(just quint-needed tree "$base") && [ "$v" = "verify-quint=false" ]; then echo "skip"; else just verify-quint; fi',
        )
        for idx, line in enumerate(good_lines):
            for dialect in ("sh", "bash"):
                with self.subTest(idx=idx, dialect=dialect):
                    doc = self.write_doc(
                        f"T99_good_{idx}_{dialect}.md",
                        make_ticket(f"```{dialect}\n{line}\n```"),
                    )
                    proc = run_shell_fences(self.stub_dir, doc)
                    self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")

    def test_non_matching_recipes_quoted_args_and_comments_pass(self) -> None:
        body = (
            "```bash\n"
            "just verify-quint-part pachinko_walk.witnesses /tmp/r; echo \"exit $?\"\n"
            "just verify-quint-join /tmp/r; echo \"exit $?\"\n"
            "rg -n 'just verify-quint([^-]|$)' AGENTS.md; echo \"exit $?\"\n"
            "# If quint/ or the Quint scripts changed:\n"
            '# just verify-quint; echo "exit $?"\n'
            "echo ok # just verify-quint\n"
            "```\n\n"
            "```text\n"
            "just verify-quint\n"
            "```\n"
        )
        doc = self.write_doc("T67-quint-leg-ceiling.md", make_ticket(body))
        proc = run_shell_fences(self.stub_dir, doc)
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")

    def test_done_ticket_with_bare_verify_quint_is_skipped(self) -> None:
        doc = self.write_doc(
            "T52-done.md",
            make_ticket('```bash\njust verify-quint; echo "exit $?"\n```', status="done"),
        )
        proc = run_shell_fences(self.stub_dir, doc)
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r}")

    def test_t60_temporary_exemption_passes_and_other_ticket_fails(self) -> None:
        bare = make_ticket('```bash\njust verify-quint; echo "exit $?"\n```')
        t60 = self.write_doc("T60-record-names-and-put-route.md", bare)
        proc_t60 = run_shell_fences(self.stub_dir, t60)
        self.assertEqual(proc_t60.returncode, 0, f"stderr={proc_t60.stderr!r}")

        other = self.write_doc("T61-other.md", bare)
        proc_other = run_shell_fences(self.stub_dir, other)
        self.assertEqual(proc_other.returncode, 1)
        self.assertIn("just verify-quint", proc_other.stderr)

    def test_bare_and_broken_conditionals_fail(self) -> None:
        bad_fences = {
            "bare": "just verify-quint",
            "bare_with_exit": 'just verify-quint; echo "exit $?"',
            "double_quoted_cmd_subst": 'log="$(just verify-quint)"',
            "double_quoted_literal": 'echo "just verify-quint"',
            "double_quoted_apostrophe_then_run": 'echo "don\'t"; just verify-quint',
            "double_quoted_hash_then_run": 'echo "a # b" && just verify-quint',
            "print_then_run_same_line": "just quint-needed branch origin/quint-spec; just verify-quint",
            "print_then_run_two_lines": (
                "just quint-needed branch origin/quint-spec\n"
                'just verify-quint; echo "exit $?"'
            ),
            "multiline_if": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; then\n'
                '  echo "verify-quint: not owed"\n'
                "else\n"
                "  just verify-quint\n"
                "fi"
            ),
            "missing_mode": (
                'if v=$(just quint-needed origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi'
            ),
            "unknown_mode": (
                'if v=$(just quint-needed bogus origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi'
            ),
            "fail_open_ne_true": (
                'if [ "$(just quint-needed branch origin/quint-spec)" != "verify-quint=true" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi'
            ),
            "missing_exit_check": (
                'v=$(just quint-needed branch origin/quint-spec); '
                'if [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi'
            ),
            "masked_else_exit": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; echo "done"; fi; echo "exit $?"'
            ),
            "unquoted_arg_after_verify": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint scratch; fi'
            ),
            "cmd_subst_in_rev": (
                'if v=$(just quint-needed branch "$(evil)") && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi'
            ),
            "suffix_escaped_qmark": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit \\$?"'
            ),
            "suffix_rcode": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "verify-quint: exit $rcode"'
            ),
            "suffix_rc_old": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "verify-quint: exit $rc_old"'
            ),
            "suffix_non_literal_qmark": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi; echo "verify-quint: exit $?"'
            ),
            "suffix_non_literal_rc": (
                'if v=$(just quint-needed branch origin/quint-spec) && [ "$v" = "verify-quint=false" ]; '
                'then echo "verify-quint: not owed"; else just verify-quint; fi; rc=$?; echo "exit $rc"'
            ),
        }
        for name, body in bad_fences.items():
            with self.subTest(case=name):
                doc = self.write_doc(
                    f"T99_bad_{name}.md",
                    make_ticket(f"```bash\n{body}\n```"),
                )
                proc = run_shell_fences(self.stub_dir, doc)
                self.assertEqual(
                    proc.returncode,
                    1,
                    f"expected failure for {name}, got exit 0 stdout={proc.stdout!r}",
                )
                self.assertIn("just verify-quint", proc.stderr)

    def test_conventions_md_is_guarded(self) -> None:
        doc = self.write_doc(
            "CONVENTIONS.md",
            '# Conventions\n\n```bash\njust verify-quint; echo "exit $?"\n```\n',
        )
        proc = run_shell_fences(self.stub_dir, doc)
        self.assertEqual(proc.returncode, 1)
        self.assertIn("just verify-quint", proc.stderr)

    def test_canonical_conditional_propagates_real_exit_status(self) -> None:
        # Prove in real sh and bash that the canonical one-line conditional
        # prints just verify-quint's real exit status (and skips cleanly on false).
        cases = (
            ("skip_on_false", "printf 'verify-quint=false\\n'; exit 0", "exit 99", "verify-quint: not owed\n", 0),
            ("run_on_false_nonzero_exit", "printf 'verify-quint=false\\n'; exit 1", "echo ran; exit 9", "ran\n", 9),
            ("run_on_true_nonzero", "printf 'verify-quint=true\\n'; exit 0", "echo ran; exit 42", "ran\n", 42),
            ("run_on_crash_empty", "exit 2", "echo ran; exit 7", "ran\n", 7),
            ("run_on_garbage", "printf 'garbage\\n'; exit 0", "echo ran; exit 3", "ran\n", 3),
        )
        canonical = (
            'if v=$(just quint-needed branch origin/quint-spec) '
            '&& [ "$v" = "verify-quint=false" ]; '
            'then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"'
        )
        canonical_rc = (
            'if v=$(just quint-needed branch origin/quint-spec) '
            '&& [ "$v" = "verify-quint=false" ]; '
            'then echo "verify-quint: not owed"; else just verify-quint; fi; '
            'rc=$?; echo "verify-quint: exit $rc"'
        )
        for name, needed_body, verify_body, prefix, code in cases:
            stub_just = self.tmp / f"just_bin_{name}"
            stub_just.mkdir()
            just_exe = stub_just / "just"
            just_exe.write_text(
                "#!/bin/sh\n"
                'if [ "$1" = "quint-needed" ]; then\n'
                f"  {needed_body}\n"
                "fi\n"
                'if [ "$1" = "verify-quint" ]; then\n'
                f"  {verify_body}\n"
                "fi\n"
                "exit 98\n",
                encoding="utf-8",
            )
            just_exe.chmod(just_exe.stat().st_mode | stat.S_IXUSR)
            env = os.environ.copy()
            env["PATH"] = f"{stub_just}:{env.get('PATH', '')}"

            for shell_name, cmd, tail in (
                ("sh", canonical, f"exit {code}\n"),
                ("bash", canonical, f"exit {code}\n"),
                ("bash", canonical_rc, f"verify-quint: exit {code}\n"),
            ):
                with self.subTest(case=name, shell=shell_name, rc=("rc=" in cmd)):
                    proc = subprocess.run(
                        [shell_name, "-c", cmd],
                        env=env,
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(proc.returncode, 0, proc.stderr)
                    self.assertEqual(proc.stdout, prefix + tail)

    def test_helper_exposed_for_direct_check(self) -> None:
        self.assertTrue(
            hasattr(shell_fences, "check_verify_quint"),
            "scripts/shell_fences.py must expose check_verify_quint",
        )


if __name__ == "__main__":
    unittest.main()
