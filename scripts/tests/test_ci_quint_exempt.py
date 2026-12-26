"""Unit tests for scripts/ci_quint_exempt.py and scripts/quint-exempt-paths.txt.

Run explicitly through `just test-ci-changes` as:
    python -B -m unittest scripts/tests/test_ci_quint_exempt.py

Standard library only. Every git test builds an isolated repository under a
temporary directory, because CI checkouts are shallow.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "ci_quint_exempt.py"
EXEMPT_LIST = REPO_ROOT / "scripts" / "quint-exempt-paths.txt"

PINNED_EXEMPT_ENTRIES = (
    # Exempt directories (10)
    ".agents/**",
    ".claude/**",
    ".codex/**",
    ".scratch/**",
    "allium-skill-reference/**",
    "docs/**",
    "double/**",
    "loadgen/**",
    "proptest-regressions/**",
    "src/**",
    # Exempt root files (19)
    ".dockerignore",
    ".markdownlint-cli2.jsonc",
    "AGENTS.md",
    "CHANGELOG.md",
    "CLAUDE.md",
    "Cargo.lock",
    "Cargo.toml",
    "Dockerfile",
    "LICENSE",
    "README.md",
    "SECURITY.md",
    "_typos.toml",
    "clippy.toml",
    "deny.toml",
    "lychee.toml",
    "renovate.json",
    "rustfmt.toml",
    "rustqual.toml",
    "taplo.toml",
)


def neutral_git_env() -> dict[str, str]:
    env = os.environ.copy()
    for key in (
        "GIT_CONFIG_PARAMETERS",
        "GIT_CONFIG_COUNT",
        "GIT_DIR",
        "GIT_WORK_TREE",
        "GIT_INDEX_FILE",
    ):
        env.pop(key, None)
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    env["GIT_CONFIG_GLOBAL"] = os.devnull
    env["LC_ALL"] = "C"
    return env


def run_git(cwd: Path, *args: str) -> str:
    proc = subprocess.run(
        ["git", "-c", "commit.gpgsign=false", *args],
        cwd=cwd,
        env=neutral_git_env(),
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise AssertionError(
            f"git {' '.join(args)} failed (exit {proc.returncode}): {proc.stderr}"
        )
    return proc.stdout.strip()


def run_classifier(
    cwd: Path,
    event: str,
    base: str,
    head: str,
    exempt_list: Path | str = EXEMPT_LIST,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    env = neutral_git_env()
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        [sys.executable, "-B", str(SCRIPT), event, base, head, str(exempt_list)],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True)
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.email", "test@example.com")
    run_git(repo, "config", "user.name", "Test User")
    (repo / "README.md").write_text("init\n", encoding="utf-8")
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "initial")
    return repo


def write_and_commit(repo: Path, files: dict[str, str], message: str) -> str:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


class ExemptListPinTests(unittest.TestCase):
    def test_exempt_list_exact_pin(self) -> None:
        self.assertTrue(EXEMPT_LIST.is_file(), f"missing {EXEMPT_LIST}")
        raw = EXEMPT_LIST.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        text = raw.decode("utf-8")
        for ch in text:
            if ch != "\n":
                self.assertNotIn(
                    unicodedata.category(ch),
                    ("Cc", "Zl", "Zp"),
                    f"forbidden control or separator character {ch!r}",
                )
        entries = []
        for line in text.split("\n"):
            if not line.strip() or line.startswith("#"):
                continue
            entries.append(line)
        self.assertEqual(tuple(entries), PINNED_EXEMPT_ENTRIES)


class ClassifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = init_repo(self.tmp)
        self.base = run_git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assert_verdict(
        self,
        proc: subprocess.CompletedProcess[str],
        want_quint: str,
        stderr_prefix: str,
    ) -> None:
        self.assertEqual(proc.returncode, 0, f"stderr={proc.stderr!r} stdout={proc.stdout!r}")
        self.assertEqual(proc.stdout, f"quint={want_quint}\n")
        self.assertTrue(proc.stderr.endswith("\n"), f"missing trailing LF: {proc.stderr!r}")
        self.assertEqual(proc.stderr.count("\n"), 1, f"expected 1 LF, got {proc.stderr!r}")
        stderr_lines = proc.stderr.splitlines()
        self.assertEqual(len(stderr_lines), 1, f"expected 1 stderr line, got {proc.stderr!r}")
        self.assertTrue(
            stderr_lines[0].startswith(stderr_prefix),
            f"expected stderr starting with {stderr_prefix!r}, got {stderr_lines[0]!r}",
        )

    def test_all_exempt_paths_returns_false(self) -> None:
        head = write_and_commit(
            self.repo,
            {
                "docs/reference/note.md": "hello\n",
                "docs/specs/pachinko.allium": "spec\n",
                "src/queue/pocket.rs": "// rust\n",
                "proptest-regressions/queue/tests/walk.txt": "cc 00\n",
                "README.md": "updated\n",
                "Cargo.toml": "[package]\n",
                ".markdownlint-cli2.jsonc": "{}\n",
            },
            "exempt changes",
        )
        proc = run_classifier(self.repo, "pull_request", self.base, head)
        self.assert_verdict(proc, "false", "ci-changes: all 7 paths exempt")

    def test_single_exempt_path_returns_false(self) -> None:
        head = write_and_commit(self.repo, {".scratch/tickets/T99.md": "note\n"}, "ticket")
        proc = run_classifier(self.repo, "pull_request", self.base, head)
        self.assert_verdict(proc, "false", "ci-changes: all 1 paths exempt")

    def test_non_pull_request_events_fallback_true(self) -> None:
        head = write_and_commit(self.repo, {"docs/a.md": "a\n"}, "doc")
        for event in ("push", "workflow_dispatch", "schedule", ""):
            with self.subTest(event=event):
                proc = run_classifier(self.repo, event, self.base, head)
                self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_missing_or_option_like_commits_fallback_true(self) -> None:
        head = write_and_commit(self.repo, {"docs/a.md": "a\n"}, "doc")
        missing = "0" * 40
        for base, target in (
            (missing, head),
            (self.base, missing),
            ("--help", head),
            (self.base, "-v"),
            ("", head),
        ):
            with self.subTest(base=base, head=target):
                proc = run_classifier(self.repo, "pull_request", base, target)
                self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_empty_diff_is_fallback_true(self) -> None:
        proc = run_classifier(self.repo, "pull_request", self.base, self.base)
        self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_git_diff_failure_outside_repo_is_fallback_true(self) -> None:
        outside = self.tmp / "not-a-repo"
        outside.mkdir()
        proc = run_classifier(outside, "pull_request", self.base, self.base)
        self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_unlisted_new_top_level_paths_are_true(self) -> None:
        for path in (".apalache.json", ".quint", "new-top-level.txt"):
            with self.subTest(path=path):
                repo = init_repo(self.tmp / path.replace(".", "dot_"))
                base = run_git(repo, "rev-parse", "HEAD")
                head = write_and_commit(repo, {path: "x\n"}, f"add {path}")
                proc = run_classifier(repo, "pull_request", base, head)
                self.assert_verdict(proc, "true", f"ci-changes: not exempt {path}")

    def test_scripts_gitattributes_is_true(self) -> None:
        head = write_and_commit(
            self.repo,
            {"scripts/.gitattributes": "* text=auto\n"},
            "add scripts/.gitattributes",
        )
        proc = run_classifier(self.repo, "pull_request", self.base, head)
        self.assert_verdict(proc, "true", "ci-changes: not exempt scripts/.gitattributes")

    def test_non_exempt_paths_stay_off_list(self) -> None:
        non_exempt = (
            "rust-toolchain.toml",
            ".editorconfig",
            ".pre-commit-config.yaml",
            ".pre-commit-fix.yaml",
            ".config/nextest.toml",
            ".gitignore",
            ".gitattributes",
            "Justfile",
            "pyproject.toml",
            "pixi.lock",
            "tools.txt",
            "tools-source.txt",
            "scripts/verify-quint.sh",
            "tools/quint/package.json",
            ".github/workflows/ci.yml",
            "quint/pachinko.qnt",
        )
        for idx, path in enumerate(non_exempt):
            with self.subTest(path=path):
                sub = self.tmp / f"nonexempt_{idx}"
                sub.mkdir()
                repo = init_repo(sub)
                base = run_git(repo, "rev-parse", "HEAD")
                head = write_and_commit(repo, {path: "changed\n"}, f"touch {path}")
                proc = run_classifier(repo, "pull_request", base, head)
                self.assert_verdict(proc, "true", f"ci-changes: not exempt {path}")

    def test_mixed_exempt_and_non_exempt_is_true(self) -> None:
        head = write_and_commit(
            self.repo,
            {
                "docs/a.md": "doc\n",
                "quint/verify.txt": "pachinko_walk max-steps=5\n",
            },
            "mixed",
        )
        proc = run_classifier(self.repo, "pull_request", self.base, head)
        self.assert_verdict(proc, "true", "ci-changes: not exempt quint/verify.txt")

    def test_rename_into_quint_is_true(self) -> None:
        base = write_and_commit(self.repo, {"docs/a.md": "same content\n"}, "add docs/a.md")
        (self.repo / "quint").mkdir(exist_ok=True)
        run_git(self.repo, "mv", "docs/a.md", "quint/a.md")
        run_git(self.repo, "commit", "-m", "rename into quint")
        head = run_git(self.repo, "rev-parse", "HEAD")
        proc = run_classifier(self.repo, "pull_request", base, head)
        self.assert_verdict(proc, "true", "ci-changes: not exempt quint/a.md")

    def test_rename_out_of_quint_is_true(self) -> None:
        base = write_and_commit(self.repo, {"quint/a.md": "same content\n"}, "add quint/a.md")
        (self.repo / "docs").mkdir(exist_ok=True)
        run_git(self.repo, "mv", "quint/a.md", "docs/a.md")
        run_git(self.repo, "commit", "-m", "rename out of quint")
        head = run_git(self.repo, "rev-parse", "HEAD")
        proc = run_classifier(self.repo, "pull_request", base, head)
        self.assert_verdict(proc, "true", "ci-changes: not exempt quint/a.md")

    def test_deleted_file_in_quint_is_true(self) -> None:
        base = write_and_commit(
            self.repo,
            {"quint/mutants/m.patch": "patch\n"},
            "add mutant",
        )
        run_git(self.repo, "rm", "quint/mutants/m.patch")
        run_git(self.repo, "commit", "-m", "delete mutant")
        head = run_git(self.repo, "rev-parse", "HEAD")
        proc = run_classifier(self.repo, "pull_request", base, head)
        self.assert_verdict(proc, "true", "ci-changes: not exempt quint/mutants/m.patch")

    def test_prefix_near_misses_are_true(self) -> None:
        near_misses = ("docs-x/a", "docsfoo", "docs", "src2/main.rs", "src_extra/a", "scripts/docs/a")
        for idx, path in enumerate(near_misses):
            with self.subTest(path=path):
                sub = self.tmp / f"near_{idx}"
                sub.mkdir()
                repo = init_repo(sub)
                base = run_git(repo, "rev-parse", "HEAD")
                head = write_and_commit(repo, {path: "x\n"}, f"add {path}")
                proc = run_classifier(repo, "pull_request", base, head)
                self.assert_verdict(proc, "true", f"ci-changes: not exempt {path}")

    def test_non_ascii_and_tab_paths_under_quint_are_true(self) -> None:
        for idx, path in enumerate(("quint/caf\u00e9.qnt", "quint/a\tb.qnt")):
            with self.subTest(path=path):
                sub = self.tmp / f"special_quint_{idx}"
                sub.mkdir()
                repo = init_repo(sub)
                base = run_git(repo, "rev-parse", "HEAD")
                head = write_and_commit(repo, {path: "x\n"}, "special path")
                proc = run_classifier(repo, "pull_request", base, head)
                self.assert_verdict(proc, "true", f"ci-changes: not exempt {path}")

    def test_non_ascii_and_tab_paths_under_exempt_dir_are_false(self) -> None:
        head = write_and_commit(
            self.repo,
            {"docs/caf\u00e9.md": "a\n", "docs/a\tb.md": "b\n"},
            "special exempt paths",
        )
        proc = run_classifier(self.repo, "pull_request", self.base, head)
        self.assert_verdict(proc, "false", "ci-changes: all 2 paths exempt")

    def test_missing_empty_comments_only_and_malformed_lists_fallback_true(self) -> None:
        head = write_and_commit(self.repo, {"docs/a.md": "a\n"}, "doc")
        missing_list = self.tmp / "does-not-exist.txt"
        proc = run_classifier(self.repo, "pull_request", self.base, head, missing_list)
        self.assert_verdict(proc, "true", "ci-changes: fallback: ")

        bad_lists: dict[str, bytes] = {
            "empty": b"",
            "blank_only": b"\n  \n\n",
            "comments_only": b"# comment\n# another\n\n",
            "bare_globstar": b"**\n",
            "leading_slash": b"/docs/**\n",
            "trailing_slash": b"docs/\n",
            "single_star": b"docs/*\n",
            "ext_glob": b"*.md\n",
            "mid_globstar": b"docs/**/sub\n",
            "parent_dotdot": b"../docs/**\n",
            "inner_dotdot": b"docs/../a.md\n",
            "dot_component": b"./docs/**\n",
            "double_slash": b"docs//a.md\n",
            "leading_space": b" docs/**\n",
            "trailing_space": b"docs/** \n",
            "question_glob": b"docs/?\n",
            "bracket_glob": b"docs/[a]\n",
            "crlf": b"docs/**\r\n",
            "nul_byte": b"docs/**\x00\n",
        }
        for name, content in bad_lists.items():
            with self.subTest(list_case=name):
                bad_file = self.tmp / f"list_{name}.txt"
                bad_file.write_bytes(content)
                proc = run_classifier(self.repo, "pull_request", self.base, head, bad_file)
                self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_depth_two_merge_base_rename_into_quint_mutants_is_not_exempt(self) -> None:
        origin = self.tmp / "origin"
        origin.mkdir()
        run_git(origin, "init", "-b", "main")
        run_git(origin, "config", "user.email", "test@example.com")
        run_git(origin, "config", "user.name", "Test User")
        write_and_commit(origin, {"docs/old.txt": "v1\n"}, "initial")

        # PR branch edits docs/old.txt (an exempt path on the PR branch alone).
        run_git(origin, "checkout", "-b", "pr")
        write_and_commit(origin, {"docs/old.txt": "v2\n"}, "pr edits old path")

        # Base branch renames docs/old.txt into quint/mutants/.
        run_git(origin, "checkout", "main")
        (origin / "quint" / "mutants").mkdir(parents=True)
        run_git(origin, "mv", "docs/old.txt", "quint/mutants/renamed.patch")
        run_git(origin, "commit", "-m", "base moves into quint/mutants")

        # Merge commit representing GitHub's pull_request merge checkout.
        run_git(origin, "merge", "--no-ff", "pr", "-m", "merge pr")

        shallow = self.tmp / "shallow"
        run_git(self.tmp, "clone", "--depth", "2", f"file://{origin}", str(shallow))

        head_sha = run_git(shallow, "rev-parse", "HEAD")
        parents = run_git(shallow, "rev-list", "--parents", "-n", "1", "HEAD").split()
        self.assertEqual(len(parents), 3)
        base_sha = parents[1]

        # Run inside a detached worktree of HEAD^1, matching CI's `changes` job.
        wt = self.tmp / "wt-base"
        run_git(shallow, "worktree", "add", "--detach", str(wt), base_sha)
        try:
            proc = run_classifier(wt, "pull_request", base_sha, head_sha)
        finally:
            run_git(shallow, "worktree", "remove", "--force", str(wt))

        self.assert_verdict(
            proc,
            "true",
            "ci-changes: not exempt quint/mutants/renamed.patch",
        )
        self.assertNotIn("fallback", proc.stderr)

    def test_exempt_list_rejects_control_chars_and_line_separators(self) -> None:
        head = write_and_commit(self.repo, {"quint/pachinko.qnt": "module m {}\n"}, "edit model")
        cases: dict[str, bytes] = {
            "comment_vt_injects_quint": b"# comment\x0bquint/**\n",
            "comment_ff_injects_quint": b"# comment\x0cquint/**\n",
            "comment_fs_injects_quint": b"# comment\x1cquint/**\n",
            "comment_gs_injects_quint": b"# comment\x1dquint/**\n",
            "comment_rs_injects_quint": b"# comment\x1equint/**\n",
            "comment_nel_injects_quint": "# comment\u0085quint/**\n".encode("utf-8"),
            "comment_ls_injects_quint": "# comment\u2028quint/**\n".encode("utf-8"),
            "comment_ps_injects_quint": "# comment\u2029quint/**\n".encode("utf-8"),
            "comment_tab": b"# comment\twith tab\ndocs/**\n",
            "comment_del": b"# comment\x7fdel\ndocs/**\n",
            "comment_c1": "# comment\u0090c1\ndocs/**\n".encode("utf-8"),
            "entry_vt": b"docs/**\x0bquint/**\n",
        }
        for name, content in cases.items():
            with self.subTest(case=name):
                bad_file = self.tmp / f"ctrl_{name}.txt"
                bad_file.write_bytes(content)
                proc = run_classifier(self.repo, "pull_request", self.base, head, bad_file)
                self.assert_verdict(proc, "true", "ci-changes: fallback: ")

    def test_git_diff_nonzero_exit_after_commits_resolve(self) -> None:
        head = write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)
        stub_dir = self.tmp / "stub-bin"
        stub_dir.mkdir()
        diff_args_log = self.tmp / "diff-args.txt"
        stub_git = stub_dir / "git"
        stub_git.write_text(
            "#!/bin/sh\n"
            "for arg in \"$@\"; do\n"
            "  if [ \"$arg\" = \"diff\" ]; then\n"
            f"    printf '%s\\n' \"$@\" > '{diff_args_log}'\n"
            "    exit 2\n"
            "  fi\n"
            "done\n"
            f"exec '{real_git}' \"$@\"\n",
            encoding="utf-8",
        )
        stub_git.chmod(stub_git.stat().st_mode | stat.S_IXUSR)

        orig_path = os.environ.get("PATH", "")
        proc = run_classifier(
            self.repo,
            "pull_request",
            self.base,
            head,
            env_overrides={"PATH": f"{stub_dir}:{orig_path}"},
        )
        self.assert_verdict(proc, "true", "ci-changes: fallback: git diff failed (exit 2)")
        logged_args = diff_args_log.read_text(encoding="utf-8").splitlines()
        self.assertIn("--ignore-submodules=none", logged_args)

    def test_emit_escapes_line_separators_in_stderr(self) -> None:
        head = write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        cases = (
            ("event_lf", "push\nquint=false", self.base, head, EXEMPT_LIST),
            ("event_ls", "push\u2028extra", self.base, head, EXEMPT_LIST),
            ("base_lf", "pull_request", "bad\nbase", head, EXEMPT_LIST),
            ("base_vt", "pull_request", "bad\x0bbase", head, EXEMPT_LIST),
            ("head_nel", "pull_request", self.base, "bad\u0085head", EXEMPT_LIST),
            ("head_ps", "pull_request", self.base, "bad\u2029head", EXEMPT_LIST),
            ("list_lf", "pull_request", self.base, head, "missing\nlist.txt"),
            ("list_ff", "pull_request", self.base, head, "missing\x0clist.txt"),
        )
        for name, event, base_rev, head_rev, list_arg in cases:
            with self.subTest(case=name):
                proc = run_classifier(self.repo, event, base_rev, head_rev, list_arg)
                self.assert_verdict(proc, "true", "ci-changes: fallback: ")


if __name__ == "__main__":
    unittest.main()
