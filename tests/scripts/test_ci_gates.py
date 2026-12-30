"""Unit tests for `scripts/ci-gates.sh` and `scripts/ci-toolchain.sh`."""

from __future__ import annotations

import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import textwrap
import tomllib
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
GATES_SCRIPT = REPO_ROOT / "scripts" / "ci-gates.sh"
TOOLCHAIN_SCRIPT = REPO_ROOT / "scripts" / "ci-toolchain.sh"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
PRECOMMIT_CFG = REPO_ROOT / ".pre-commit-config.yaml"
PYPROJECT_TOML = REPO_ROOT / "pyproject.toml"
JUSTFILE = REPO_ROOT / "Justfile"


def write_executable(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def run_sh(script: Path, args: list[str], *, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["sh", str(script), *args],
        cwd=cwd,
        env=env,
        check=False,
        capture_output=True,
        text=True,
    )


def parse_summary_gates(stdout: str) -> list[str]:
    gates: list[str] = []
    in_table = False
    for line in stdout.splitlines():
        if line.startswith("------------------"):
            in_table = True
            continue
        if in_table:
            if not line.strip():
                break
            gates.append(line.split()[0])
    return gates


def split_workflow_jobs(workflow_text: str) -> dict[str, list[str]]:
    """Return {job_name: lines} for each top-level job under `jobs:`."""
    jobs: dict[str, list[str]] = {}
    current_job: str | None = None
    for line in workflow_text.splitlines():
        m = re.match(r"^  ([a-zA-Z0-9_-]+):\s*$", line)
        if m:
            current_job = m.group(1)
            jobs[current_job] = []
            continue
        if current_job is not None:
            jobs[current_job].append(line)
    return jobs


def extract_ci_gates_for_jobs(workflow_text: str) -> dict[str, set[str]]:
    """Extract gate names passed to `sh scripts/ci-gates.sh ...` per job in ci.yml."""
    per_job: dict[str, set[str]] = {}
    for job_name, lines in split_workflow_jobs(workflow_text).items():
        i = 0
        while i < len(lines):
            line = lines[i]
            if "sh scripts/ci-gates.sh" in line:
                parts = [line.split("sh scripts/ci-gates.sh", 1)[1].strip()]
                while parts[-1].endswith("\\") and i + 1 < len(lines):
                    parts[-1] = parts[-1][:-1].strip()
                    i += 1
                    parts.append(lines[i].strip())
                tokens = " ".join(parts).split()
                gates: set[str] = set()
                for tok in tokens:
                    gates.update(g for g in tok.split(",") if g)
                per_job.setdefault(job_name, set()).update(gates)
            i += 1
    return per_job


def extract_precommit_hook_entries(cfg_text: str) -> dict[str, str]:
    """Return {hook_id: entry} for hooks declared in .pre-commit-config.yaml."""
    entries: dict[str, str] = {}
    current_id: str | None = None
    for line in cfg_text.splitlines():
        m_id = re.match(r"^\s*-\s*id:\s*(\S+)\s*$", line)
        if m_id:
            current_id = m_id.group(1)
            entries.setdefault(current_id, "")
            continue
        if current_id:
            m_entry = re.match(r"^\s*entry:\s*(.+?)\s*$", line)
            if m_entry and not entries[current_id]:
                entries[current_id] = m_entry.group(1).strip("'\"")
    return entries


def extract_justfile_recipe_body(justfile_text: str, recipe_name: str) -> list[str]:
    """Return non-empty, non-comment command lines from a recipe in Justfile."""
    header_re = re.compile(rf"^{re.escape(recipe_name)}(?:\s+[^:]*)?:(?!=)")
    lines = justfile_text.splitlines()
    for idx, line in enumerate(lines):
        if header_re.match(line):
            body: list[str] = []
            for next_line in lines[idx + 1 :]:
                if not next_line.strip():
                    continue
                if not next_line[0].isspace():
                    break
                stripped = next_line.strip()
                if stripped.startswith("#"):
                    continue
                body.append(stripped)
            return body
    raise AssertionError(f"recipe '{recipe_name}' not found in Justfile")


EXPECTED_INDIRECT_RECIPE_BODIES: dict[str, list[str]] = {
    "toml-check": [
        "taplo fmt --check",
        "taplo lint",
    ],
    "test-doc": [
        'LD_LIBRARY_PATH="{{pixi_lib}}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" DYLD_FALLBACK_LIBRARY_PATH="{{pixi_lib}}${DYLD_FALLBACK_LIBRARY_PATH:+:$DYLD_FALLBACK_LIBRARY_PATH}" PYTHONHOME="{{justfile_directory()}}/.pixi/envs/default" cargo test --doc --workspace --all-features --locked',
    ],
    "check-docs": [
        "prek run --all-files markdownlint-cli2 typos lychee",
        "bg-validate-docs",
        "python scripts/diagrams.py --check",
    ],
    "check-agents": [
        "python -B -m unittest discover -s tests/scripts",
        "python -B scripts/check_agents.py",
    ],
    "check-specs": [
        "set -eu",
        "fmt=text",
        'if [ "${GITHUB_ACTIONS:-}" = "true" ]; then',
        "fmt=github",
        "fi",
        'alliumpy gate --fail-on info --fail-on-findings --format "$fmt" docs/specs/',
        'alliumpy gate --fail-on info --fail-on-findings --format "$fmt" crates/record-queue/specs/',
        "python -B scripts/check_specs.py",
    ],
    "py-lint": [
        "ruff check --cache-dir target/ruff-cache --config crates/record-queue-py/pyproject.toml crates/record-queue-py/python crates/record-queue-py/tests",
        "ruff format --check --cache-dir target/ruff-cache --config crates/record-queue-py/pyproject.toml crates/record-queue-py/python crates/record-queue-py/tests",
    ],
    "py-typecheck": [
        'ty check --python "$PYO3_PYTHON" --extra-search-path crates/record-queue-py/python crates/record-queue-py/python crates/record-queue-py/tests',
    ],
}


def verify_indirect_recipe_bodies(justfile_text: str) -> list[str]:
    """Return failure messages if any indirectly covered Justfile recipe changed."""
    errors: list[str] = []
    for recipe, expected in EXPECTED_INDIRECT_RECIPE_BODIES.items():
        actual = extract_justfile_recipe_body(justfile_text, recipe)
        if actual != expected:
            errors.append(
                f"Justfile recipe '{recipe}' changed ({actual!r} != {expected!r}); "
                "update CI so the new or changed command runs there, then update EXPECTED_INDIRECT_RECIPE_BODIES"
            )
    return errors


class CiGatesTests(unittest.TestCase):
    def test_unknown_and_empty_track_fail(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            for args in (
                ["bogus-gate"],
                ["lint-no-rust,bogus-gate"],
                [""],
                ["--collect", str(root), "bogus-gate"],
            ):
                with self.subTest(args=args):
                    res = run_sh(GATES_SCRIPT, args, cwd=root)
                    self.assertEqual(res.returncode, 2)

    def test_collect_failure_modes_and_failures_last_ordering(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            state = root / "state"
            state.mkdir()

            (state / "lint-no-rust.secs").write_text("3\n", encoding="utf-8")
            (state / "lint-no-rust.status").write_text("0\n", encoding="utf-8")
            (state / "lint-no-rust.log").write_text("lint ok\n", encoding="utf-8")

            (state / "clippy.secs").write_text("2\n", encoding="utf-8")
            (state / "clippy.status").write_text("1\n", encoding="utf-8")
            (state / "clippy.log").write_text("clippy warning\n", encoding="utf-8")

            (state / "test.secs").write_text("1\n", encoding="utf-8")
            (state / "test.status").write_text("137\n", encoding="utf-8")
            (state / "test.log").write_text("killed\n", encoding="utf-8")

            # Missing status file
            (state / "deny.log").write_text("partial\n", encoding="utf-8")

            # Invalid status file
            (state / "metrics.status").write_text("not-a-number\n", encoding="utf-8")

            # Passing gate after failing ones, with no trailing newline in log
            (state / "doc.secs").write_text("4\n", encoding="utf-8")
            (state / "doc.status").write_text("0\n", encoding="utf-8")
            (state / "doc.log").write_text("doc ok", encoding="utf-8")

            res = run_sh(
                GATES_SCRIPT,
                ["--collect", str(state), "clippy,lint-no-rust,test", "deny,metrics,doc"],
                cwd=root,
            )
            self.assertEqual(res.returncode, 1)

            pos_lint = res.stdout.index("::group::lint-no-rust (PASS, 3s)")
            pos_doc = res.stdout.index("::group::doc (PASS, 4s)")
            pos_clippy = res.stdout.index("::group::clippy (FAIL: exit 1, 2s)")
            pos_test = res.stdout.index("::group::test (FAIL: signal 9 (exit 137), 1s)")
            pos_deny = res.stdout.index("::group::deny (FAIL: missing status, -s)")
            pos_metrics = res.stdout.index("::group::metrics (FAIL: invalid status (not-a-number), -s)")
            self.assertLess(pos_lint, pos_clippy)
            self.assertLess(pos_doc, pos_clippy)
            self.assertLess(pos_doc, pos_test)
            self.assertLess(pos_doc, pos_deny)
            self.assertLess(pos_doc, pos_metrics)

            self.assertIn("doc ok\n::endgroup::\n", res.stdout)
            self.assertIn("::error::Gate clippy failed (exit 1)", res.stdout)
            self.assertIn("::error::Gate test failed (signal 9 (exit 137))", res.stdout)
            self.assertIn("::error::Gate deny failed (missing status)", res.stdout)
            self.assertIn("::error::Gate metrics failed (invalid status (not-a-number))", res.stdout)

    def test_parallel_tracks_collect_all_gates_and_clean_llvm_cov_target(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            fake_bin = root / "bin"
            fake_bin.mkdir()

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
            base_env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}"}

            res_ok = run_sh(
                GATES_SCRIPT,
                ["clippy,doc", "coverage", "fmt-check,deps-unused"],
                cwd=root,
                env=base_env,
            )
            self.assertEqual(res_ok.returncode, 0, res_ok.stdout + res_ok.stderr)
            self.assertEqual(
                parse_summary_gates(res_ok.stdout),
                ["clippy", "doc", "coverage", "fmt-check", "deps-unused"],
            )
            self.assertFalse((root / "target" / "llvm-cov-target").exists())
            self.assertTrue((root / "target" / "llvm-cov" / "lcov.info").is_file())

            # Failing clippy still runs doc on the same track and prints clippy last.
            res_fail = run_sh(
                GATES_SCRIPT,
                ["clippy,doc", "fmt-check"],
                cwd=root,
                env={**base_env, "FAIL_GATE": "clippy"},
            )
            self.assertEqual(res_fail.returncode, 1)
            self.assertIn("::error::Gate clippy failed (exit 7)", res_fail.stdout)
            self.assertIn("::group::doc (PASS,", res_fail.stdout)
            self.assertLess(
                res_fail.stdout.index("::group::doc (PASS,"),
                res_fail.stdout.index("::group::clippy (FAIL: exit 7,"),
            )

    def test_split_lint_hooks_are_all_covered_across_lint_and_check(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            fake_bin = root / "bin"
            fake_bin.mkdir()
            calls = root / "calls.log"

            write_executable(
                fake_bin / "just",
                f'#!/bin/sh\nprintf "just|%s|PREK_SKIP=%s\\n" "$*" "${{PREK_SKIP:-}}" >> "{calls}"\nexit 0\n',
            )

            env = {**os.environ, "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}", "PREK_SKIP": "caller-leak"}
            res = run_sh(GATES_SCRIPT, ["lint-no-rust"], cwd=root, env=env)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            lines = calls.read_text(encoding="utf-8").splitlines()
            just_lines = [line for line in lines if line.startswith("just|lint|")]
            self.assertEqual(len(just_lines), 1, lines)
            skipped = {h for h in just_lines[0].split("PREK_SKIP=", 1)[1].split(",") if h}
            self.assertTrue(skipped, "lint-no-rust must skip the Rust-dependent hooks")

            # Verify ci.yml schedules lint-no-rust in `lint` and every skipped hook in `check`.
            ci_jobs = extract_ci_gates_for_jobs(CI_WORKFLOW.read_text(encoding="utf-8"))
            self.assertIn("lint-no-rust", ci_jobs.get("lint", set()))

            precommit_entries = extract_precommit_hook_entries(PRECOMMIT_CFG.read_text(encoding="utf-8"))
            check_gates = ci_jobs.get("check", set())
            for hook in skipped:
                self.assertIn(hook, check_gates, f"hook '{hook}' is skipped in lint-no-rust but not run in check")
                self.assertEqual(
                    precommit_entries.get(hook),
                    f"just {hook}",
                    f"hook '{hook}' entry in .pre-commit-config.yaml must match `just {hook}` run in check",
                )

    def test_every_pyproject_recipe_is_covered_by_ci(self) -> None:
        py = tomllib.loads(PYPROJECT_TOML.read_text(encoding="utf-8"))
        recipes: list[str] = py["tool"]["biscuit-games-tooling"]["recipes"]

        workflow_text = CI_WORKFLOW.read_text(encoding="utf-8")
        job_lines = split_workflow_jobs(workflow_text)
        ci_gates = extract_ci_gates_for_jobs(workflow_text)
        required_jobs = ("check", "lint")
        all_ci_gates = set().union(*(ci_gates.get(j, set()) for j in required_jobs))

        # Direct `just <recipe>` steps in required jobs (e.g. check-clean).
        direct_steps: dict[str, set[str]] = {}
        for job_name in required_jobs:
            text = "\n".join(job_lines.get(job_name, []))
            direct_steps[job_name] = set(re.findall(r"\bjust\s+([a-zA-Z0-9_-]+)", text))

        # Hooks executed by `lint-no-rust`: all hooks in .pre-commit-config.yaml minus LINT_SKIP_HOOKS.
        all_hooks = set(extract_precommit_hook_entries(PRECOMMIT_CFG.read_text(encoding="utf-8")))
        gates_src = GATES_SCRIPT.read_text(encoding="utf-8")
        m_skip = re.search(r"^LINT_SKIP_HOOKS='([^']+)'", gates_src, re.MULTILINE)
        self.assertIsNotNone(m_skip)
        skipped_in_lint = set((m_skip.group(1) if m_skip else "").split(","))
        hooks_run_in_lint = all_hooks - skipped_in_lint

        # Explicit coverage rules for recipes run via another gate, hook, or named step.
        indirect_hooks: dict[str, set[str]] = {
            "toml-check": {"toml-check"},
            "check-docs": {"markdownlint-cli2", "typos", "lychee", "validate-docs", "diagrams"},
            "check-agents": {"validate-agents"},
            "check-specs": {"check-specs"},
            "py-lint": {"py-lint"},
            "py-typecheck": {"py-typecheck"},
        }
        self.assertEqual(set(EXPECTED_INDIRECT_RECIPE_BODIES), set(indirect_hooks) | {"test-doc"})

        justfile_text = JUSTFILE.read_text(encoding="utf-8")
        body_errors = verify_indirect_recipe_bodies(justfile_text)
        self.assertEqual(body_errors, [], "\n".join(body_errors))

        # Negative control: adding a command to any indirectly covered recipe fails with an update-CI message,
        # while a comment line is ignored.
        for recipe in sorted(EXPECTED_INDIRECT_RECIPE_BODIES):
            with self.subTest(mutated_recipe=recipe):
                mutated = re.sub(
                    rf"(^{re.escape(recipe)}(?:\s+[^:]*)?:(?!=).*$)",
                    r"\1\n    # harmless comment\n    echo unverified-extra-check",
                    justfile_text,
                    count=1,
                    flags=re.MULTILINE,
                )
                self.assertNotEqual(mutated, justfile_text)
                mutated_errors = verify_indirect_recipe_bodies(mutated)
                self.assertEqual(len(mutated_errors), 1, mutated_errors)
                self.assertIn(recipe, mutated_errors[0])
                self.assertIn("update CI", mutated_errors[0])

                comment_only = re.sub(
                    rf"(^{re.escape(recipe)}(?:\s+[^:]*)?:(?!=).*$)",
                    r"\1\n    # harmless comment",
                    justfile_text,
                    count=1,
                    flags=re.MULTILINE,
                )
                self.assertEqual(verify_indirect_recipe_bodies(comment_only), [])

        ci_cache_action = (REPO_ROOT / ".github" / "actions" / "ci-cache" / "action.yml").read_text(encoding="utf-8")
        for recipe in recipes:
            with self.subTest(recipe=recipe):
                if recipe == "check-toolchain":
                    check_text = "\n".join(job_lines["check"])
                    self.assertIn("uses: ./.github/actions/ci-cache", check_text)
                    self.assertIn("profile: check", check_text)
                    self.assertIn("sh scripts/ci-toolchain.sh verify", ci_cache_action)
                    self.assertIn("just check-toolchain", TOOLCHAIN_SCRIPT.read_text(encoding="utf-8"))
                elif recipe == "lint":
                    self.assertIn("lint-no-rust", ci_gates.get("lint", set()))
                    self.assertTrue(skipped_in_lint.issubset(ci_gates.get("check", set())))
                elif recipe == "test-doc":
                    self.assertIn("test", ci_gates.get("check", set()))
                    self.assertIn(
                        "cargo test --doc --workspace --all-features --locked",
                        extract_justfile_recipe_body(justfile_text, "test"),
                    )
                elif recipe in indirect_hooks:
                    self.assertTrue(
                        indirect_hooks[recipe].issubset(hooks_run_in_lint),
                        f"recipe '{recipe}' missing hook(s): {sorted(indirect_hooks[recipe] - hooks_run_in_lint)}",
                    )
                    if recipe == "check-agents":
                        self.assertIn("script-tests", ci_gates.get("lint", set()))
                else:
                    covered = recipe in all_ci_gates or any(recipe in direct_steps[j] for j in required_jobs)
                    self.assertTrue(covered, f"pyproject.toml recipe '{recipe}' is not run by CI")

        # `check-clean` is appended after `recipes` by `just check` and must run in each gate job.
        for job_name in required_jobs:
            self.assertIn("check-clean", direct_steps[job_name], f"job '{job_name}' missing `just check-clean`")

    def test_verify_toolchain_refuses_deletion_outside_github_actions_and_repairs_in_ci(self) -> None:
        with tempfile.TemporaryDirectory(prefix="test-ci-gates-") as td:
            root = Path(td)
            repo = root / "repo"
            repo.mkdir()
            (repo / "rust-toolchain.toml").write_text('[toolchain]\nchannel = "1.99.1"\n', encoding="utf-8")
            host = "x86_64-unknown-linux-gnu"
            rustup_home = root / "rustup"
            tc_name = f"1.99.1-{host}"
            tc_dir = rustup_home / "toolchains" / tc_name
            tc_hash = rustup_home / "update-hashes" / tc_name
            tc_hash.parent.mkdir(parents=True, exist_ok=True)
            tc_hash.write_text("hash\n", encoding="utf-8")
            llvm_profdata = tc_dir / "lib" / "rustlib" / host / "bin" / "llvm-profdata"

            (tc_dir / "share" / "doc").mkdir(parents=True, exist_ok=True)
            (tc_dir / "share" / "man").mkdir(parents=True, exist_ok=True)
            write_executable(llvm_profdata, "#!/bin/sh\nprintf 'llvm-profdata 1.0\\n'\n")

            fake_bin = root / "bin"
            fake_bin.mkdir()
            log_file = root / "tc.log"

            write_executable(
                fake_bin / "rustc",
                textwrap.dedent(
                    f"""\
                    #!/bin/sh
                    [ "${{RUSTUP_AUTO_INSTALL:-}}" = "0" ] || exit 9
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
                    f'#!/bin/sh\n[ "${{RUSTUP_AUTO_INSTALL:-}}" = "0" ] || exit 9\nprintf "{tool} 1.99.1\\n"\n',
                )
            write_executable(
                fake_bin / "rustup",
                f'#!/bin/sh\nprintf "rustup %s\\n" "$*" >> "{log_file}"\nexit 0\n',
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
                    fi
                    exit 0
                    """
                ),
            )

            base_env = {
                **os.environ,
                "PATH": f"{fake_bin}:{os.environ.get('PATH', '')}",
                "RUSTUP_HOME": str(rustup_home),
            }
            base_env.pop("GITHUB_ACTIONS", None)

            # 1. Passing offline proof succeeds even without GITHUB_ACTIONS.
            ok_res = run_sh(TOOLCHAIN_SCRIPT, ["verify"], cwd=repo, env=base_env)
            self.assertEqual(ok_res.returncode, 0, ok_res.stdout + ok_res.stderr)

            # 2. Failed proof refuses to delete toolchain when GITHUB_ACTIONS != true.
            llvm_profdata.unlink()
            refuse_res = run_sh(TOOLCHAIN_SCRIPT, ["verify"], cwd=repo, env=base_env)
            self.assertEqual(refuse_res.returncode, 2)
            self.assertIn("GITHUB_ACTIONS=true", refuse_res.stderr)
            self.assertTrue(tc_dir.exists())

            prune_refuse = run_sh(TOOLCHAIN_SCRIPT, ["prune"], cwd=repo, env=base_env)
            self.assertEqual(prune_refuse.returncode, 2)
            self.assertTrue((tc_dir / "share" / "doc").exists())

            # 3. With GITHUB_ACTIONS=true, failed proof deletes, reinstalls, prunes, and re-proves.
            ci_env = {**base_env, "GITHUB_ACTIONS": "true"}
            repair_res = run_sh(TOOLCHAIN_SCRIPT, ["verify"], cwd=repo, env=ci_env)
            self.assertEqual(repair_res.returncode, 0, repair_res.stdout + repair_res.stderr)
            log_text = log_file.read_text(encoding="utf-8")
            self.assertIn(f"rustup toolchain uninstall {tc_name}", log_text)
            self.assertIn("just install-toolchain", log_text)
            self.assertFalse((tc_dir / "share" / "doc").exists())
            self.assertFalse((tc_dir / "share" / "man").exists())

            # 4. Still broken after reinstall fails loudly.
            llvm_profdata.unlink()
            fail_res = run_sh(TOOLCHAIN_SCRIPT, ["verify"], cwd=repo, env={**ci_env, "REINSTALL_FIXES": "0"})
            self.assertNotEqual(fail_res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
