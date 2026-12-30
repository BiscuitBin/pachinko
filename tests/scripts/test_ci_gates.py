"""Unit tests for `scripts/ci-gates.sh`."""

from __future__ import annotations

import os
from pathlib import Path
import signal
import stat
import subprocess
import tempfile
import textwrap
import time
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "ci-gates.sh"


def write_executable(path: Path, text: str) -> None:
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def run_script(args: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(SCRIPT), *args],
        cwd=cwd,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )


class CiGatesTests(unittest.TestCase):
    def test_unknown_gate_fails_for_all_subcommands(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            state = root / "state"
            for args in (
                ["start-bg", str(state), "bogus-gate"],
                ["wait-bg", str(state), "bogus-gate"],
                ["collect", str(state), "lint", "bogus-gate"],
                ["run", str(state), "bogus-gate"],
            ):
                with self.subTest(args=args):
                    res = run_script(args, cwd=root)
                    self.assertEqual(res.returncode, 2)
                    self.assertIn("unknown gate: bogus-gate", res.stderr)

    def test_collect_failure_modes_and_failures_last_ordering(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            state = root / "state"
            state.mkdir()
            (state / "job.start").write_text("100\n", encoding="utf-8")

            # Passing gate: lint
            (state / "lint.start").write_text("101\n", encoding="utf-8")
            (state / "lint.end").write_text("104\n", encoding="utf-8")
            (state / "lint.status").write_text("0\n", encoding="utf-8")
            (state / "lint.log").write_text("lint ok\n", encoding="utf-8")

            # Non-zero exit gate: clippy (placed before passing doc to test ordering)
            (state / "clippy.start").write_text("101\n", encoding="utf-8")
            (state / "clippy.end").write_text("103\n", encoding="utf-8")
            (state / "clippy.status").write_text("1\n", encoding="utf-8")
            (state / "clippy.log").write_text("clippy warning\n", encoding="utf-8")

            # Signal exit gate: test (SIGKILL -> 137)
            (state / "test.start").write_text("101\n", encoding="utf-8")
            (state / "test.end").write_text("102\n", encoding="utf-8")
            (state / "test.status").write_text("137\n", encoding="utf-8")
            (state / "test.log").write_text("killed\n", encoding="utf-8")

            # Missing status gate: deny (never wrote status)
            (state / "deny.log").write_text("partial\n", encoding="utf-8")

            # Corrupt status gate: metrics
            (state / "metrics.status").write_text("not-a-number\n", encoding="utf-8")

            # Passing gate after failing ones: doc
            (state / "doc.start").write_text("102\n", encoding="utf-8")
            (state / "doc.end").write_text("105\n", encoding="utf-8")
            (state / "doc.status").write_text("0\n", encoding="utf-8")
            (state / "doc.log").write_text("doc ok", encoding="utf-8")  # intentionally no trailing newline

            res = run_script(
                ["collect", str(state), "clippy", "lint", "test", "deny", "metrics", "doc"],
                cwd=root,
            )
            self.assertEqual(res.returncode, 1)

            # Passing groups come before failing groups.
            pos_lint = res.stdout.index("::group::lint (PASS, 3s)")
            pos_doc = res.stdout.index("::group::doc (PASS, 3s)")
            pos_clippy = res.stdout.index("::group::clippy (FAIL: exit 1, 2s)")
            pos_test = res.stdout.index("::group::test (FAIL: signal 9 (exit 137), 1s)")
            pos_deny = res.stdout.index("::group::deny (FAIL: missing status, -s)")
            pos_metrics = res.stdout.index("::group::metrics (FAIL: invalid status (not-a-number), -s)")
            self.assertLess(pos_lint, pos_clippy)
            self.assertLess(pos_doc, pos_clippy)
            self.assertLess(pos_doc, pos_test)
            self.assertLess(pos_doc, pos_deny)
            self.assertLess(pos_doc, pos_metrics)

            # ::endgroup:: starts on its own line even when log had no trailing newline.
            self.assertIn("doc ok\n::endgroup::\n", res.stdout)

            # ::error:: emitted for every failing gate.
            self.assertIn("::error::Gate clippy failed (exit 1)", res.stdout)
            self.assertIn("::error::Gate test failed (signal 9 (exit 137))", res.stdout)
            self.assertIn("::error::Gate deny failed (missing status)", res.stdout)
            self.assertIn("::error::Gate metrics failed (invalid status (not-a-number))", res.stdout)

    def test_background_start_wait_and_killed_detection(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            state = root / "state"

            write_executable(
                fake_bin / "rustup",
                textwrap.dedent(
                    """\
                    #!/bin/sh
                    sleep "${FAKE_RUSTUP_SLEEP:-0}"
                    printf 'rustup args: %s\\n' "$*"
                    exit "${FAKE_RUSTUP_EXIT:-0}"
                    """
                ),
            )

            base_env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            # 1. Detached background process succeeds across separate script invocations.
            env_ok = {**base_env, "FAKE_RUSTUP_SLEEP": "0.3", "FAKE_RUSTUP_EXIT": "0"}
            start_res = run_script(["start-bg", str(state), "toolchain"], cwd=root, env=env_ok)
            self.assertEqual(start_res.returncode, 0, start_res.stderr)
            wait_res = run_script(["wait-bg", str(state), "toolchain"], cwd=root, env=env_ok)
            self.assertEqual(wait_res.returncode, 0, wait_res.stdout + wait_res.stderr)
            self.assertIn("rustup args: toolchain install", wait_res.stdout)

            # 2. Detached background process killed mid-flight fails with missing status.
            env_kill = {**base_env, "FAKE_RUSTUP_SLEEP": "5", "FAKE_RUSTUP_EXIT": "0"}
            start_kill = run_script(["start-bg", str(state), "toolchain"], cwd=root, env=env_kill)
            self.assertEqual(start_kill.returncode, 0, start_kill.stderr)
            pid = int((state / "toolchain.pid").read_text(encoding="utf-8").strip())
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                os.kill(pid, signal.SIGKILL)
            # Wait briefly for kernel to reap killed process.
            for _ in range(20):
                try:
                    os.kill(pid, 0)
                except ProcessLookupError:
                    break
                time.sleep(0.05)
            wait_kill = run_script(["wait-bg", str(state), "toolchain"], cwd=root, env=env_kill)
            self.assertEqual(wait_kill.returncode, 1)
            self.assertIn("::error::Gate toolchain failed (missing status)", wait_kill.stdout)

    def test_run_collects_all_tracks_and_cleans_llvm_cov_target(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            state = root / "state"

            write_executable(
                fake_bin / "just",
                textwrap.dedent(
                    """\
                    #!/bin/sh
                    recipe=$1
                    printf 'ran just %s\\n' "$recipe"
                    if [ "$recipe" = "coverage" ]; then
                        mkdir -p target/llvm-cov-target target/llvm-cov
                        printf 'SF:x\\n' > target/llvm-cov-target/obj
                        printf 'TN:\\n' > target/llvm-cov/lcov.info
                    fi
                    if [ "${FAIL_GATE:-}" = "$recipe" ]; then
                        printf 'forced failure in %s\\n' "$recipe" >&2
                        exit 7
                    fi
                    exit 0
                    """
                ),
            )
            write_executable(
                fake_bin / "python",
                "#!/bin/sh\nprintf 'ran python %s\\n' \"$*\"\nexit 0\n",
            )
            write_executable(
                fake_bin / "docker",
                "#!/bin/sh\nprintf 'ran docker %s\\n' \"$*\"\nexit 0\n",
            )

            base_env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            # Passing run with background image gate.
            res_bg = run_script(["start-bg", str(state), "image"], cwd=root, env=base_env)
            self.assertEqual(res_bg.returncode, 0, res_bg.stderr)
            res_run = run_script(["run", str(state), "image"], cwd=root, env=base_env)
            self.assertEqual(res_run.returncode, 0, res_run.stdout + res_run.stderr)
            self.assertIn("::group::image (PASS,", res_run.stdout)
            self.assertIn("::group::coverage (PASS,", res_run.stdout)
            self.assertIn("::group::script-tests (PASS,", res_run.stdout)
            # Coverage cleaned target/llvm-cov-target but kept lcov.info.
            self.assertFalse((root / "target" / "llvm-cov-target").exists())
            self.assertTrue((root / "target" / "llvm-cov" / "lcov.info").is_file())

            # Failing clippy still runs remaining gates in the rust track and prints clippy last.
            fail_env = {**base_env, "FAIL_GATE": "clippy"}
            res_bg2 = run_script(["start-bg", str(state), "image"], cwd=root, env=fail_env)
            self.assertEqual(res_bg2.returncode, 0, res_bg2.stderr)
            res_fail = run_script(["run", str(state), "image"], cwd=root, env=fail_env)
            self.assertEqual(res_fail.returncode, 1)
            self.assertIn("::error::Gate clippy failed (exit 7)", res_fail.stdout)
            self.assertIn("::group::doc (PASS,", res_fail.stdout)
            self.assertLess(
                res_fail.stdout.index("::group::doc (PASS,"),
                res_fail.stdout.index("::group::clippy (FAIL: exit 7,"),
            )


if __name__ == "__main__":
    unittest.main()
