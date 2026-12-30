"""Unit tests for `scripts/ci-gates.sh`."""

from __future__ import annotations

import os
from pathlib import Path
import re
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
    path.parent.mkdir(parents=True, exist_ok=True)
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


def wait_until(predicate, *, timeout: float = 5.0) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def parse_summary_gates(stdout: str) -> list[str]:
    gates: list[str] = []
    in_table = False
    for line in stdout.splitlines():
        if line.startswith("------------------"):
            in_table = True
            continue
        if in_table:
            if not line.strip() or line.startswith("TEMP-TIMING"):
                break
            gates.append(line.split()[0])
    return gates


class CiGatesTests(unittest.TestCase):
    def test_unknown_gate_fails_for_all_subcommands(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            state = root / "state"
            for args in (
                ["start-bg", str(state), "bogus-gate"],
                ["wait-bg", str(state), "bogus-gate"],
                ["collect", str(state), "lint", "bogus-gate"],
            ):
                with self.subTest(args=args):
                    res = run_script(args, cwd=root)
                    self.assertEqual(res.returncode, 2)
                    self.assertIn("unknown gate: bogus-gate", res.stderr)

            # `run` takes only <state_dir>; extra arguments are rejected.
            extra_res = run_script(["run", str(state), "image"], cwd=root)
            self.assertEqual(extra_res.returncode, 2)

    def test_collect_failure_modes_and_failures_last_ordering(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            state = root / "state"
            state.mkdir()
            # Timestamps are in tenths of a second.
            (state / "job.start").write_text("1000\n", encoding="utf-8")

            # Passing gate: lint (3.4s)
            (state / "lint.start").write_text("1010\n", encoding="utf-8")
            (state / "lint.end").write_text("1044\n", encoding="utf-8")
            (state / "lint.status").write_text("0\n", encoding="utf-8")
            (state / "lint.log").write_text("lint ok\n", encoding="utf-8")

            # Non-zero exit gate: clippy (2.5s, placed before passing doc to test ordering)
            (state / "clippy.start").write_text("1010\n", encoding="utf-8")
            (state / "clippy.end").write_text("1035\n", encoding="utf-8")
            (state / "clippy.status").write_text("1\n", encoding="utf-8")
            (state / "clippy.log").write_text("clippy warning\n", encoding="utf-8")

            # Signal exit gate: test (SIGKILL -> 137)
            (state / "test.start").write_text("1010\n", encoding="utf-8")
            (state / "test.end").write_text("1022\n", encoding="utf-8")
            (state / "test.status").write_text("137\n", encoding="utf-8")
            (state / "test.log").write_text("killed\n", encoding="utf-8")

            # Missing status gate: deny (never wrote status)
            (state / "deny.log").write_text("partial\n", encoding="utf-8")

            # Corrupt status gate: metrics
            (state / "metrics.status").write_text("not-a-number\n", encoding="utf-8")

            # Passing gate after failing ones: doc (no trailing newline in log)
            (state / "doc.start").write_text("1020\n", encoding="utf-8")
            (state / "doc.end").write_text("1050\n", encoding="utf-8")
            (state / "doc.status").write_text("0\n", encoding="utf-8")
            (state / "doc.log").write_text("doc ok", encoding="utf-8")

            res = run_script(
                ["collect", str(state), "clippy", "lint", "test", "deny", "metrics", "doc"],
                cwd=root,
            )
            self.assertEqual(res.returncode, 1)

            pos_lint = res.stdout.index("::group::lint (PASS, 3.4s)")
            pos_doc = res.stdout.index("::group::doc (PASS, 3.0s)")
            pos_clippy = res.stdout.index("::group::clippy (FAIL: exit 1, 2.5s)")
            pos_test = res.stdout.index("::group::test (FAIL: signal 9 (exit 137), 1.2s)")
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
                    printf 'ready\\n' > "$FAKE_READY"
                    while [ ! -f "$FAKE_GO" ]; do
                        sleep 0.01
                    done
                    printf 'rustup args: %s\\n' "$*"
                    exit "${FAKE_RUSTUP_EXIT:-0}"
                    """
                ),
            )

            base_env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            # 1. Detached background process stays alive after start-bg and succeeds on wait-bg.
            ready1 = root / "ready1"
            go1 = root / "go1"
            env_ok = {**base_env, "FAKE_READY": str(ready1), "FAKE_GO": str(go1), "FAKE_RUSTUP_EXIT": "0"}
            start_res = run_script(["start-bg", str(state), "toolchain"], cwd=root, env=env_ok)
            self.assertEqual(start_res.returncode, 0, start_res.stderr)
            self.assertTrue(wait_until(ready1.is_file), "background worker did not reach ready marker")
            self.assertFalse((state / "toolchain.status").exists())
            go1.write_text("go\n", encoding="utf-8")
            wait_res = run_script(["wait-bg", str(state), "toolchain"], cwd=root, env=env_ok)
            self.assertEqual(wait_res.returncode, 0, wait_res.stdout + wait_res.stderr)
            self.assertIn("rustup args: toolchain install", wait_res.stdout)

            # 2. Detached background process killed mid-flight fails with missing status.
            ready2 = root / "ready2"
            go2 = root / "go2"
            env_kill = {**base_env, "FAKE_READY": str(ready2), "FAKE_GO": str(go2), "FAKE_RUSTUP_EXIT": "0"}
            start_kill = run_script(["start-bg", str(state), "toolchain"], cwd=root, env=env_kill)
            self.assertEqual(start_kill.returncode, 0, start_kill.stderr)
            self.assertTrue(wait_until(ready2.is_file), "background worker did not reach ready marker")
            pid = int((state / "toolchain.pid").read_text(encoding="utf-8").strip())
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                os.kill(pid, signal.SIGKILL)
            self.assertTrue(
                wait_until(lambda: not self._pid_alive(pid)),
                "killed process was not reaped",
            )
            wait_kill = run_script(["wait-bg", str(state), "toolchain"], cwd=root, env=env_kill)
            self.assertEqual(wait_kill.returncode, 1)
            self.assertIn("::error::Gate toolchain failed (missing status)", wait_kill.stdout)

    @staticmethod
    def _pid_alive(pid: int) -> bool:
        try:
            os.kill(pid, 0)
            return True
        except ProcessLookupError:
            return False

    def test_split_lint_skipped_and_run_sets_are_identical(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
            (repo / "README.md").write_text("# demo\n", encoding="utf-8")
            subprocess.run(["git", "add", "README.md"], cwd=repo, check=True)
            # Untracked file ensures the untracked pass executes too.
            (repo / "untracked.md").write_text("# new\n", encoding="utf-8")

            fake_bin = root / "bin"
            fake_bin.mkdir()
            calls = root / "calls.log"
            state = root / "state"

            write_executable(
                fake_bin / "just",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    printf 'just|%s|PREK_SKIP=%s\\n' "$*" "${{PREK_SKIP:-}}" >> "{calls}"
                    exit 0
                    """
                ),
            )
            write_executable(
                fake_bin / "prek",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    printf 'prek|%s|PREK_SKIP=%s\\n' "$*" "${{PREK_SKIP:-}}" >> "{calls}"
                    exit 0
                    """
                ),
            )

            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}", "PREK_SKIP": "caller-leak"}
            res_other = run_script(["_exec-gate", str(state), "lint-other"], cwd=repo, env=env)
            self.assertEqual(res_other.returncode, 0, res_other.stderr)
            res_md = run_script(["_exec-gate", str(state), "lint-markdownlint"], cwd=repo, env=env)
            self.assertEqual(res_md.returncode, 0, res_md.stderr)

            lines = calls.read_text(encoding="utf-8").splitlines()
            just_lines = [line for line in lines if line.startswith("just|lint|")]
            self.assertEqual(len(just_lines), 1, lines)
            skipped_raw = just_lines[0].split("PREK_SKIP=", 1)[1]
            skipped_set = {h for h in skipped_raw.split(",") if h}
            self.assertTrue(skipped_set, "lint-other must skip at least one hook")

            prek_lines = [line for line in lines if line.startswith("prek|")]
            self.assertEqual(len(prek_lines), 2, lines)

            tracked_hooks: set[str] = set()
            untracked_hooks: set[str] = set()
            for line in prek_lines:
                _, cmd_args, skip_part = line.split("|")
                self.assertEqual(skip_part, "PREK_SKIP=", "lint-markdownlint must unset PREK_SKIP")
                tokens = cmd_args.split()
                if "--all-files" in tokens:
                    idx = tokens.index("--all-files")
                    tracked_hooks.update(tokens[idx + 1 :])
                elif "--files" in tokens:
                    cfg_idx = tokens.index(".pre-commit-config.yaml")
                    files_idx = tokens.index("--files")
                    untracked_hooks.update(tokens[cfg_idx + 1 : files_idx])
                    self.assertIn("untracked.md", tokens[files_idx + 1 :])
                else:
                    self.fail(f"unexpected prek invocation: {line}")

            self.assertEqual(tracked_hooks, skipped_set)
            self.assertEqual(untracked_hooks, skipped_set)

    def test_run_requires_image_and_collects_exact_track_gates(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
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
            write_executable(fake_bin / "prek", "#!/bin/sh\nprintf 'ran prek %s\\n' \"$*\"\nexit 0\n")
            write_executable(fake_bin / "python", "#!/bin/sh\nprintf 'ran python %s\\n' \"$*\"\nexit 0\n")
            write_executable(fake_bin / "docker", "#!/bin/sh\nprintf 'ran docker %s\\n' \"$*\"\nexit 0\n")

            base_env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            # 1. With image started, `run` succeeds, cleans target/llvm-cov-target,
            # and collects the exact gates the tracks started plus image.
            res_bg = run_script(["start-bg", str(state), "image"], cwd=repo, env=base_env)
            self.assertEqual(res_bg.returncode, 0, res_bg.stderr)
            res_run = run_script(["run", str(state)], cwd=repo, env=base_env)
            self.assertEqual(res_run.returncode, 0, res_run.stdout + res_run.stderr)
            self.assertFalse((repo / "target" / "llvm-cov-target").exists())
            self.assertTrue((repo / "target" / "llvm-cov" / "lcov.info").is_file())

            collected = parse_summary_gates(res_run.stdout)
            status_files = {p.stem for p in state.glob("*.status")}
            self.assertEqual(len(collected), len(set(collected)), f"duplicate collected gates: {collected}")
            self.assertEqual(set(collected), status_files)
            self.assertIn("image", collected)
            self.assertIn("lint-markdownlint", collected)
            self.assertIn("lint-other", collected)
            self.assertIn("script-tests", collected)

            # Verify script source directly: tracks launched in run_all + image == collected gates.
            script_text = SCRIPT.read_text(encoding="utf-8")
            track_gates: list[str] = []
            for match in re.finditer(r'^\s*run_track "\$run_dir" \S+ (.+?) &$', script_text, re.MULTILINE):
                track_gates.extend(match.group(1).split())
            self.assertEqual(set(track_gates) | {"image"}, set(collected))

            # 2. If image was never started and clippy fails, `run` fails for both,
            # still runs remaining rust-track gates, and prints failures last.
            fail_state = root / "state-fail"
            fail_env = {**base_env, "FAIL_GATE": "clippy"}
            res_fail = run_script(["run", str(fail_state)], cwd=repo, env=fail_env)
            self.assertEqual(res_fail.returncode, 1)
            self.assertIn("::error::Gate image failed (missing status)", res_fail.stdout)
            self.assertIn("::error::Gate clippy failed (exit 7)", res_fail.stdout)
            self.assertIn("::group::doc (PASS,", res_fail.stdout)
            self.assertLess(
                res_fail.stdout.index("::group::doc (PASS,"),
                res_fail.stdout.index("::group::clippy (FAIL: exit 7,"),
            )
            self.assertLess(
                res_fail.stdout.index("::group::doc (PASS,"),
                res_fail.stdout.index("::group::image (FAIL: missing status,"),
            )

    def test_verify_toolchain_passes_repairs_and_fails_loudly(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            (repo / "rust-toolchain.toml").write_text(
                '[toolchain]\nchannel = "1.99.1"\nprofile = "minimal"\n',
                encoding="utf-8",
            )
            host = "x86_64-unknown-linux-gnu"
            rustup_home = root / "rustup"
            tc_name = f"1.99.1-{host}"
            tc_dir = rustup_home / "toolchains" / tc_name
            tc_hash = rustup_home / "update-hashes" / tc_name
            tc_hash.parent.mkdir(parents=True, exist_ok=True)
            tc_hash.write_text("hash\n", encoding="utf-8")

            fake_bin = root / "bin"
            fake_bin.mkdir()
            log_file = root / "tc.log"
            reinstalled_marker = root / "reinstalled"

            llvm_profdata = tc_dir / "lib" / "rustlib" / host / "bin" / "llvm-profdata"

            def populate_toolchain(*, include_llvm: bool) -> None:
                (tc_dir / "share" / "doc").mkdir(parents=True, exist_ok=True)
                (tc_dir / "share" / "man").mkdir(parents=True, exist_ok=True)
                if include_llvm:
                    write_executable(llvm_profdata, "#!/bin/sh\nprintf 'llvm-profdata 1.0\\n'\nexit 0\n")

            populate_toolchain(include_llvm=True)

            write_executable(
                fake_bin / "rustc",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    [ "${{RUSTUP_AUTO_INSTALL:-}}" = "0" ] || {{ printf 'missing RUSTUP_AUTO_INSTALL=0\\n' >&2; exit 9; }}
                    case "$1" in
                        --version) printf 'rustc 1.99.1\\n' ;;
                        --print) printf '%s\\n' "{tc_dir}" ;;
                        -vV) printf 'rustc 1.99.1\\nhost: {host}\\n' ;;
                    esac
                    """
                ),
            )
            for tool in ("cargo", "rustfmt", "clippy-driver", "rustdoc"):
                write_executable(
                    fake_bin / tool,
                    textwrap.dedent(
                        f"""\
                        #!/bin/sh
                        [ "${{RUSTUP_AUTO_INSTALL:-}}" = "0" ] || {{ printf 'missing RUSTUP_AUTO_INSTALL=0\\n' >&2; exit 9; }}
                        printf '{tool} 1.99.1\\n'
                        """
                    ),
                )
            write_executable(
                fake_bin / "rustup",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    printf 'rustup %s\\n' "$*" >> "{log_file}"
                    exit 0
                    """
                ),
            )
            write_executable(
                fake_bin / "just",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    printf 'just %s\\n' "$*" >> "{log_file}"
                    if [ "$1" = "install-toolchain" ]; then
                        mkdir -p "{tc_dir}/share/doc" "{tc_dir}/share/man" "{llvm_profdata.parent}"
                        if [ "${{REINSTALL_FIXES:-1}}" = "1" ]; then
                            printf '#!/bin/sh\\nprintf "llvm-profdata 1.0\\\\n"\\n' > "{llvm_profdata}"
                            chmod +x "{llvm_profdata}"
                        fi
                        printf 'yes\\n' > "{reinstalled_marker}"
                    fi
                    exit 0
                    """
                ),
            )

            env = {
                **os.environ,
                "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}",
                "RUSTUP_HOME": str(rustup_home),
            }

            # 1. All checks pass offline with no reinstall.
            ok_res = run_script(["verify-toolchain"], cwd=repo, env=env)
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)
            self.assertFalse(reinstalled_marker.exists())

            # 2. Missing llvm-profdata triggers uninstall + reinstall + prune + re-prove.
            llvm_profdata.unlink()
            repair_res = run_script(["verify-toolchain"], cwd=repo, env=env)
            self.assertEqual(repair_res.returncode, 0, repair_res.stdout + repair_res.stderr)
            self.assertTrue(reinstalled_marker.exists())
            log_text = log_file.read_text(encoding="utf-8")
            self.assertIn(f"rustup toolchain uninstall {tc_name}", log_text)
            self.assertIn("just install-toolchain", log_text)
            self.assertFalse((tc_dir / "share" / "doc").exists())
            self.assertFalse((tc_dir / "share" / "man").exists())

            # 3. Still broken after reinstall fails loudly.
            llvm_profdata.unlink()
            fail_res = run_script(
                ["verify-toolchain"],
                cwd=repo,
                env={**env, "REINSTALL_FIXES": "0"},
            )
            self.assertNotEqual(fail_res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
