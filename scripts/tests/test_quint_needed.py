"""Unit tests for scripts/quint_needed.py and scripts/quint-local-paths.txt.

Run explicitly through `just test-ci-changes` as:
    python -B -m unittest scripts/tests/test_quint_needed.py

Standard library only. Every git test builds an isolated repository under a
temporary directory, because CI checkouts are shallow.
"""

from __future__ import annotations

import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unicodedata
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT = REPO_ROOT / "scripts" / "quint_needed.py"
CI_LIST = REPO_ROOT / "scripts" / "quint-exempt-paths.txt"
LOCAL_LIST = REPO_ROOT / "scripts" / "quint-local-paths.txt"
JUSTFILE = REPO_ROOT / "Justfile"

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import ci_quint_exempt  # noqa: E402

PINNED_RUN_LOCAL = (
    "quint/**",
    "scripts/check-apalache-pin.sh",
    "scripts/check-quint-evaluator-pin.sh",
    "scripts/install-apalache.sh",
    "scripts/install-quint-evaluator.sh",
    "scripts/verify-quint-model.py",
    "scripts/verify-quint.sh",
    "tools/quint/**",
)

PINNED_DEFER_TO_CI = (
    # Shared infrastructure (7)
    ".gitattributes",
    ".gitignore",
    "Justfile",
    "pixi.lock",
    "pyproject.toml",
    "tools-source.txt",
    "tools.txt",
    # CI-only and non-verifier directories (5)
    ".config/**",
    ".github/**",
    "scripts/tests/**",
    "tools/quint-studio/**",
    "tools/smolvm/**",
    # Non-Quint root configs (4)
    ".editorconfig",
    ".pre-commit-config.yaml",
    ".pre-commit-fix.yaml",
    "rust-toolchain.toml",
    # Non-verifier scripts and classifier files (15)
    "scripts/check-effects.sh",
    "scripts/check-quint-studio-pin.sh",
    "scripts/check-quint.sh",
    "scripts/check-smolvm-pin.sh",
    "scripts/ci_quint_exempt.py",
    "scripts/diagrams.py",
    "scripts/initialize.sh",
    "scripts/install-quint-studio.sh",
    "scripts/install-smolvm.sh",
    "scripts/quint-exempt-paths.txt",
    "scripts/quint-local-paths.txt",
    "scripts/quint_needed.py",
    "scripts/shell_fences.py",
    "scripts/smolvm.sh",
    "scripts/studio.sh",
)


def neutral_git_env() -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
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
    *args: str,
    ci_list: Path | str | None = CI_LIST,
    local_list: Path | str | None = LOCAL_LIST,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    env = neutral_git_env()
    if env_overrides:
        env.update(env_overrides)
    cmd = [sys.executable, "-B", str(SCRIPT), *args]
    if ci_list is not None:
        cmd.append(str(ci_list))
    if local_list is not None:
        cmd.append(str(local_list))
    return subprocess.run(
        cmd,
        cwd=cwd,
        env=env,
        capture_output=True,
        check=False,
    )


def init_repo(root: Path) -> Path:
    repo = root / "repo"
    repo.mkdir(parents=True)
    run_git(repo, "init", "-b", "main")
    run_git(repo, "config", "user.email", "test@example.com")
    run_git(repo, "config", "user.name", "Test User")
    (repo / "README.md").write_text("init\n", encoding="utf-8")
    (repo / ".gitignore").write_text(
        ".DS_Store\n/.quint/\n/_apalache-out/\n",
        encoding="utf-8",
    )
    run_git(repo, "add", ".")
    run_git(repo, "commit", "-m", "initial")
    return repo


def write_files(repo: Path, files: dict[str, str]) -> None:
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")


def write_and_commit(repo: Path, files: dict[str, str], message: str) -> str:
    write_files(repo, files)
    run_git(repo, "add", "-A")
    run_git(repo, "commit", "-m", message)
    return run_git(repo, "rev-parse", "HEAD")


class LocalListPinAndPartitionTests(unittest.TestCase):
    def test_local_list_exact_pin(self) -> None:
        self.assertTrue(LOCAL_LIST.is_file(), f"missing {LOCAL_LIST}")
        raw = LOCAL_LIST.read_bytes()
        self.assertTrue(raw.endswith(b"\n"))
        text = raw.decode("utf-8")
        for ch in text:
            if ch != "\n":
                self.assertNotIn(
                    unicodedata.category(ch),
                    ("Cc", "Zl", "Zp"),
                    f"forbidden control or separator character {ch!r}",
                )
        sections: dict[str, list[str]] = {}
        current: str | None = None
        for line in text.split("\n"):
            if not line.strip() or line.startswith("#"):
                continue
            if line.startswith("[") and line.endswith("]"):
                current = line[1:-1]
                self.assertNotIn(current, sections)
                sections[current] = []
                continue
            self.assertIsNotNone(current)
            sections[current].append(line)
        self.assertEqual(set(sections.keys()), {"run-local", "defer-to-ci"})
        self.assertEqual(tuple(sections["run-local"]), PINNED_RUN_LOCAL)
        self.assertEqual(tuple(sections["defer-to-ci"]), PINNED_DEFER_TO_CI)

    def test_three_classes_are_pairwise_disjoint(self) -> None:
        import quint_needed

        ci_rules = ci_quint_exempt.load_exempt_list(str(CI_LIST))
        run_local, defer_to_ci = quint_needed.load_local_lists(str(LOCAL_LIST))
        self.assertIsNone(quint_needed.rules_overlap(ci_rules, defer_to_ci))
        self.assertIsNone(quint_needed.rules_overlap(ci_rules, run_local))
        self.assertIsNone(quint_needed.rules_overlap(defer_to_ci, run_local))

    def test_rules_overlap_whole_path_components(self) -> None:
        import quint_needed

        self.assertIsNotNone(
            quint_needed.rules_overlap(
                (frozenset({"README.md"}), ()),
                (frozenset({"README.md"}), ()),
            )
        )
        self.assertIsNone(
            quint_needed.rules_overlap(
                (frozenset({"README.md"}), ()),
                (frozenset({"LICENSE"}), ()),
            )
        )
        self.assertIsNotNone(
            quint_needed.rules_overlap(
                (frozenset(), (("docs",),)),
                (frozenset({"docs/a.md"}), ()),
            )
        )
        self.assertIsNone(
            quint_needed.rules_overlap(
                (frozenset(), (("docs",),)),
                (frozenset({"docs"}), ()),
            )
        )
        self.assertIsNone(
            quint_needed.rules_overlap(
                (frozenset(), (("docs",),)),
                (frozenset({"docs-x/a.md"}), ()),
            )
        )
        self.assertIsNotNone(
            quint_needed.rules_overlap(
                (frozenset(), (("docs",),)),
                (frozenset(), (("docs", "sub"),)),
            )
        )
        self.assertIsNone(
            quint_needed.rules_overlap(
                (frozenset(), (("docs",),)),
                (frozenset(), (("docs-x",),)),
            )
        )

    def test_every_tracked_file_is_classified(self) -> None:
        import quint_needed

        ci_rules = ci_quint_exempt.load_exempt_list(str(CI_LIST))
        run_local, defer_to_ci = quint_needed.load_local_lists(str(LOCAL_LIST))
        proc = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=REPO_ROOT,
            env=neutral_git_env(),
            capture_output=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        tracked = [chunk.decode("utf-8") for chunk in proc.stdout[:-1].split(b"\x00")]
        self.assertGreater(len(tracked), 0)

        unclassified: list[str] = []
        multi: list[str] = []
        for path in tracked:
            hits = sum(
                1
                for rules in (ci_rules, defer_to_ci, run_local)
                if ci_quint_exempt.is_exempt(path, *rules)
            )
            if hits == 0:
                unclassified.append(path)
            elif hits > 1:
                multi.append(path)
        self.assertEqual(unclassified, [], f"unclassified tracked files: {unclassified}")
        self.assertEqual(multi, [], f"multiply classified tracked files: {multi}")

    def assert_recipe_block_pin(
        self,
        text: str,
        recipe: str,
        expected_header: str,
        expected_body: tuple[str, ...],
    ) -> None:
        lines = text.splitlines()
        pattern = re.compile(rf"^{re.escape(recipe)}(?:[: \t]|$)")
        headers = [i for i, line in enumerate(lines) if pattern.match(line)]
        self.assertEqual(len(headers), 1, f"expected 1 {recipe} header, found {headers}")
        idx = headers[0]
        self.assertGreater(idx, 0, f"{recipe} header at line 1 has no comment above it")
        self.assertTrue(
            lines[idx - 1].startswith("#"),
            f"line above {recipe} header must be a comment, got {lines[idx - 1]!r}",
        )
        self.assertEqual(lines[idx], expected_header)
        block: list[str] = []
        for line in lines[idx + 1 :]:
            if line != "" and not line.startswith((" ", "\t")):
                break
            block.append(line)
        while block and block[-1] == "":
            block.pop()
        self.assertEqual(tuple(block), expected_body)

    def test_justfile_verify_quint_and_quint_needed_recipe_pins(self) -> None:
        text = JUSTFILE.read_text(encoding="utf-8")
        self.assert_recipe_block_pin(
            text,
            "verify-quint",
            'verify-quint dir="quint":',
            ('    @sh scripts/verify-quint.sh --whole "$1"',),
        )
        self.assert_recipe_block_pin(
            text,
            "quint-needed",
            'quint-needed mode="" rev="" ci_list="scripts/quint-exempt-paths.txt" local_list="scripts/quint-local-paths.txt":',
            ('    @python -B scripts/quint_needed.py "$1" "$2" "$3" "$4"',),
        )

    def test_justfile_recipe_pin_rejects_negative_mutations(self) -> None:
        real_text = JUSTFILE.read_text(encoding="utf-8")
        specs = (
            (
                "verify-quint",
                'verify-quint dir="quint":',
                ('    @sh scripts/verify-quint.sh --whole "$1"',),
            ),
            (
                "quint-needed",
                'quint-needed mode="" rev="" ci_list="scripts/quint-exempt-paths.txt" local_list="scripts/quint-local-paths.txt":',
                ('    @python -B scripts/quint_needed.py "$1" "$2" "$3" "$4"',),
            ),
        )
        for recipe, header, body in specs:
            body_line = body[0]
            mutations = {
                "attribute_above_header": real_text.replace(header, f"[no-cd]\n{header}", 1),
                "blank_above_header": real_text.replace(header, f"\n{header}", 1),
                "no_comment_at_top": f"{header}\n{body_line}\n",
                "second_command_adjacent": real_text.replace(
                    body_line, f"{body_line}\n    @echo extra", 1
                ),
                "second_command_after_blank": real_text.replace(
                    body_line, f"{body_line}\n\n    @echo extra", 1
                ),
                "altered_header": real_text.replace(header, f"{recipe}:", 1),
                "altered_body": real_text.replace(body_line, "    @echo wrong", 1),
                "duplicate_header": f"{real_text}\n# dup\n{header}\n{body_line}\n",
                "missing_header": real_text.replace(f"{header}\n{body_line}\n", "", 1),
            }
            for name, mutated in mutations.items():
                with self.subTest(recipe=recipe, mutation=name):
                    with self.assertRaises(AssertionError):
                        self.assert_recipe_block_pin(mutated, recipe, header, body)


class QuintNeededClassifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self.repo = init_repo(self.tmp)
        self.base = run_git(self.repo, "rev-parse", "HEAD")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def assert_verdict(
        self,
        proc: subprocess.CompletedProcess[bytes],
        want_needed: str,
        stderr_prefix: str,
    ) -> None:
        self.assertEqual(
            proc.returncode,
            0,
            f"stderr={proc.stderr!r} stdout={proc.stdout!r}",
        )
        self.assertEqual(proc.stdout, f"verify-quint={want_needed}\n".encode("utf-8"))
        stderr_text = proc.stderr.decode("utf-8")
        self.assertTrue(
            stderr_text.endswith("\n"),
            f"missing trailing LF: {stderr_text!r}",
        )
        self.assertEqual(
            stderr_text.count("\n"),
            1,
            f"expected 1 LF, got {stderr_text!r}",
        )
        stderr_lines = stderr_text.splitlines()
        self.assertEqual(len(stderr_lines), 1, f"expected 1 stderr line, got {stderr_text!r}")
        self.assertTrue(
            stderr_lines[0].startswith(stderr_prefix),
            f"expected stderr starting with {stderr_prefix!r}, got {stderr_lines[0]!r}",
        )

    def test_clean_committed_tree_is_false(self) -> None:
        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                proc = run_classifier(self.repo, mode, "HEAD")
                self.assert_verdict(proc, "false", "quint-needed: no changed paths")

    def test_gitignored_files_stay_false(self) -> None:
        write_files(
            self.repo,
            {
                ".quint/apalache-dist/x": "ignored\n",
                "_apalache-out/run.log": "ignored\n",
                "quint/mutants/.DS_Store": "ignored\n",
            },
        )
        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                proc = run_classifier(self.repo, mode, "HEAD")
                self.assert_verdict(proc, "false", "quint-needed: no changed paths")

    def test_staged_unstaged_untracked_under_quint_are_true(self) -> None:
        # Untracked
        write_files(self.repo, {"quint/new.qnt": "module m {}\n"})
        self.assert_verdict(
            run_classifier(self.repo, "branch", "HEAD"),
            "true",
            "quint-needed: model input quint/new.qnt",
        )
        # Staged
        run_git(self.repo, "add", "quint/new.qnt")
        self.assert_verdict(
            run_classifier(self.repo, "branch", "HEAD"),
            "true",
            "quint-needed: model input quint/new.qnt",
        )
        # Staged then removed from working tree
        (self.repo / "quint" / "new.qnt").unlink()
        self.assert_verdict(
            run_classifier(self.repo, "branch", "HEAD"),
            "true",
            "quint-needed: model input quint/new.qnt",
        )
        # Commit and test unstaged edit plus staged-then-reverted
        write_and_commit(self.repo, {"quint/pachinko.qnt": "v1\n"}, "add model")
        (self.repo / "quint" / "pachinko.qnt").write_text("v2\n", encoding="utf-8")
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD"),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )
        run_git(self.repo, "add", "quint/pachinko.qnt")
        (self.repo / "quint" / "pachinko.qnt").write_text("v1\n", encoding="utf-8")
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD"),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )

    def test_comment_and_whitespace_edits_under_quint_are_true(self) -> None:
        write_and_commit(
            self.repo,
            {"quint/pachinko.qnt": "module p {}\n", "quint/verify.txt": "pachinko_walk max-steps=5\n"},
            "add model",
        )
        (self.repo / "quint" / "pachinko.qnt").write_text(
            "// comment only\nmodule p {}\n",
            encoding="utf-8",
        )
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD"),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )
        run_git(self.repo, "checkout", "--", "quint/pachinko.qnt")
        (self.repo / "quint" / "verify.txt").write_text(
            "pachinko_walk max-steps=5\n\n",
            encoding="utf-8",
        )
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD"),
            "true",
            "quint-needed: model input quint/verify.txt",
        )

    def test_deleted_mutant_and_renames_in_and_out_of_quint_are_true(self) -> None:
        base = write_and_commit(
            self.repo,
            {"quint/mutants/m.patch": "patch\n", "docs/a.md": "same\n", "quint/b.qnt": "same2\n"},
            "seed files",
        )
        run_git(self.repo, "rm", "quint/mutants/m.patch")
        run_git(self.repo, "commit", "-m", "delete mutant")
        self.assert_verdict(
            run_classifier(self.repo, "branch", base),
            "true",
            "quint-needed: model input quint/mutants/m.patch",
        )

        # Rename into quint
        base2 = run_git(self.repo, "rev-parse", "HEAD")
        run_git(self.repo, "mv", "docs/a.md", "quint/a.md")
        run_git(self.repo, "commit", "-m", "rename into quint")
        self.assert_verdict(
            run_classifier(self.repo, "branch", base2),
            "true",
            "quint-needed: model input quint/a.md",
        )

        # Rename out of quint
        base3 = run_git(self.repo, "rev-parse", "HEAD")
        run_git(self.repo, "mv", "quint/b.qnt", "docs/b.qnt")
        run_git(self.repo, "commit", "-m", "rename out of quint")
        self.assert_verdict(
            run_classifier(self.repo, "branch", base3),
            "true",
            "quint-needed: model input quint/b.qnt",
        )

    def test_all_run_local_model_inputs_are_true(self) -> None:
        samples = (
            "quint/pachinko.qnt",
            "scripts/verify-quint.sh",
            "scripts/verify-quint-model.py",
            "scripts/install-apalache.sh",
            "scripts/install-quint-evaluator.sh",
            "scripts/check-apalache-pin.sh",
            "scripts/check-quint-evaluator-pin.sh",
            "tools/quint/package.json",
        )
        for idx, path in enumerate(samples):
            with self.subTest(path=path):
                repo = init_repo(self.tmp / f"runlocal_{idx}")
                base = run_git(repo, "rev-parse", "HEAD")
                write_and_commit(repo, {path: "changed\n"}, f"touch {path}")
                self.assert_verdict(
                    run_classifier(repo, "branch", base),
                    "true",
                    f"quint-needed: model input {path}",
                )

    def test_ci_exempt_and_defer_to_ci_paths_are_false_in_both_modes(self) -> None:
        skipped = (
            "crates/libpachinko/src/lib.rs",
            "docs/specs/pachinko.allium",
            ".scratch/tickets/T99.md",
            "Justfile",
            "pyproject.toml",
            "pixi.lock",
            ".gitattributes",
            ".gitignore",
            "tools.txt",
            "tools-source.txt",
            ".github/workflows/ci.yml",
            "scripts/ci_quint_exempt.py",
            "scripts/quint_needed.py",
            "scripts/quint-local-paths.txt",
            "scripts/shell_fences.py",
            "scripts/tests/test_quint_needed.py",
            "tools/smolvm/smolvm.txt",
            ".editorconfig",
            "rust-toolchain.toml",
        )
        write_and_commit(self.repo, {p: "changed\n" for p in skipped}, "skipped changes")
        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                self.assert_verdict(
                    run_classifier(self.repo, mode, self.base),
                    "false",
                    "quint-needed: all 19 paths skipped (3 ci-exempt, 16 deferred to CI)",
                )

    def test_mixed_skipped_with_model_input_or_unclassified_is_true(self) -> None:
        write_and_commit(
            self.repo,
            {"docs/a.md": "doc\n", "Justfile": "recipe:\n", "quint/verify.txt": "x\n"},
            "mixed model input",
        )
        self.assert_verdict(
            run_classifier(self.repo, "branch", self.base),
            "true",
            "quint-needed: model input quint/verify.txt",
        )
        repo2 = init_repo(self.tmp / "mixed_unclass")
        base2 = run_git(repo2, "rev-parse", "HEAD")
        write_and_commit(
            repo2,
            {"docs/a.md": "doc\n", "Justfile": "recipe:\n", ".apalache.json": "{}\n"},
            "mixed unclassified",
        )
        self.assert_verdict(
            run_classifier(repo2, "branch", base2),
            "true",
            "quint-needed: unclassified .apalache.json",
        )

    def test_unclassified_paths_and_near_misses_fail_closed_true(self) -> None:
        unclassified = (
            ".apalache.json",
            ".quint/foo",
            "_apalache-out/log.txt",
            "scripts/.gitattributes",
            "tools/.gitattributes",
            "scripts/new-helper.py",
            "new-top-level.txt",
            "quint",
            "tools/quint",
            "quint2/a",
            "tools/quint2/a",
            "scripts/tests_extra/a",
            "docs-x/a",
            "docs",
        )
        for idx, path in enumerate(unclassified):
            with self.subTest(path=path):
                repo = init_repo(self.tmp / f"unclass_{idx}")
                base = run_git(repo, "rev-parse", "HEAD")
                write_files(repo, {path: "x\n"})
                run_git(repo, "add", "-f", path)
                run_git(repo, "commit", "-m", f"add {path}")
                self.assert_verdict(
                    run_classifier(repo, "branch", base),
                    "true",
                    f"quint-needed: unclassified {path}",
                )

    def test_non_ascii_and_tab_paths(self) -> None:
        for idx, path in enumerate(("quint/caf\u00e9.qnt", "quint/a\tb.qnt")):
            with self.subTest(path=path):
                repo = init_repo(self.tmp / f"special_q_{idx}")
                base = run_git(repo, "rev-parse", "HEAD")
                write_and_commit(repo, {path: "x\n"}, "special")
                self.assert_verdict(
                    run_classifier(repo, "branch", base),
                    "true",
                    f"quint-needed: model input {path}",
                )
        write_and_commit(
            self.repo,
            {"docs/caf\u00e9.md": "a\n", "docs/a\tb.md": "b\n"},
            "special skipped",
        )
        self.assert_verdict(
            run_classifier(self.repo, "branch", self.base),
            "false",
            "quint-needed: all 2 paths skipped (2 ci-exempt, 0 deferred to CI)",
        )

    def test_branch_mode_merge_base_drops_base_only_quint_commit(self) -> None:
        run_git(self.repo, "checkout", "-b", "feature")
        write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "feature doc")

        # Base gains a quint/ commit that feature lacks.
        run_git(self.repo, "checkout", "main")
        write_and_commit(self.repo, {"quint/pachinko.qnt": "base edit\n"}, "base quint")

        run_git(self.repo, "checkout", "feature")
        self.assert_verdict(
            run_classifier(self.repo, "branch", "main"),
            "false",
            "quint-needed: all 1 paths skipped (1 ci-exempt, 0 deferred to CI)",
        )

        # Merging main brings the base quint/ commit in; diffing from pre-merge commit sees it.
        pre_merge = run_git(self.repo, "rev-parse", "HEAD")
        run_git(self.repo, "merge", "--no-ff", "main", "-m", "merge main")
        self.assert_verdict(
            run_classifier(self.repo, "branch", pre_merge),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )
        # Against main itself, feature adds no quint/ change over main.
        self.assert_verdict(
            run_classifier(self.repo, "branch", "main"),
            "false",
            "quint-needed: all 1 paths skipped (1 ci-exempt, 0 deferred to CI)",
        )

    def test_tree_mode_direct_comparison_reuse_descendant_rebase_and_sibling(self) -> None:
        # Commit C edits quint/verify.txt (verified green at C).
        run_git(self.repo, "checkout", "-b", "lane")
        commit_c = write_and_commit(
            self.repo,
            {"quint/verify.txt": "pachinko_walk max-steps=6\n", "docs/note.md": "v1\n"},
            "verified at C",
        )
        # Descendant edits only skipped paths (including Justfile): reused (false).
        write_and_commit(
            self.repo,
            {"docs/note.md": "v2\n", "Justfile": "check:\n"},
            "fix round",
        )
        self.assert_verdict(
            run_classifier(self.repo, "tree", commit_c),
            "false",
            "quint-needed: all 2 paths skipped (1 ci-exempt, 1 deferred to CI)",
        )

        # Descendant edits quint/: invalidated (true).
        write_and_commit(self.repo, {"quint/pachinko.qnt": "edited\n"}, "edit model")
        self.assert_verdict(
            run_classifier(self.repo, "tree", commit_c),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )

        # Rebased / sibling branch with identical quint/verify.txt bytes: reused (false)!
        run_git(self.repo, "checkout", "-b", "rebased", self.base)
        write_and_commit(
            self.repo,
            {"quint/verify.txt": "pachinko_walk max-steps=6\n", "docs/other.md": "rebased\n"},
            "rebased identical quint",
        )
        self.assert_verdict(
            run_classifier(self.repo, "tree", commit_c),
            "false",
            "quint-needed: all 2 paths skipped (2 ci-exempt, 0 deferred to CI)",
        )

        # Sibling branch WITHOUT C's quint/verify.txt edit: not reused (true)!
        run_git(self.repo, "checkout", "-b", "sibling", self.base)
        write_and_commit(self.repo, {"docs/sibling.md": "sib\n"}, "sibling doc")
        self.assert_verdict(
            run_classifier(self.repo, "tree", commit_c),
            "true",
            "quint-needed: model input quint/verify.txt",
        )

    def test_branch_mode_in_shallow_repo_falls_back_true(self) -> None:
        origin = init_repo(self.tmp / "shallow_origin")
        write_and_commit(origin, {"docs/a.md": "a\n"}, "commit 2")
        write_and_commit(origin, {"docs/b.md": "b\n"}, "commit 3")

        shallow = self.tmp / "shallow_clone"
        run_git(self.tmp, "clone", "--depth", "2", f"file://{origin}", str(shallow))

        # Even though HEAD~1 resolves and shares a merge-base in depth-2 history,
        # branch mode in a shallow repository must fall back to true.
        self.assert_verdict(
            run_classifier(shallow, "branch", "HEAD~1"),
            "true",
            "quint-needed: fallback: ",
        )
        # Direct tree comparison against HEAD still works in a shallow repo.
        self.assert_verdict(
            run_classifier(shallow, "tree", "HEAD"),
            "false",
            "quint-needed: no changed paths",
        )

    def test_criss_cross_multiple_merge_bases_falls_back_true(self) -> None:
        # Build two branches with two common ancestors (criss-cross merge).
        run_git(self.repo, "checkout", "-b", "b1")
        c1 = write_and_commit(self.repo, {"docs/c1.md": "1\n"}, "c1")
        run_git(self.repo, "checkout", "-b", "b2", self.base)
        c2 = write_and_commit(self.repo, {"docs/c2.md": "2\n"}, "c2")

        run_git(self.repo, "checkout", "b1")
        run_git(self.repo, "merge", "--no-ff", c2, "-m", "m1")
        run_git(self.repo, "checkout", "b2")
        run_git(self.repo, "merge", "--no-ff", c1, "-m", "m2")

        self.assert_verdict(
            run_classifier(self.repo, "branch", "b1"),
            "true",
            "quint-needed: fallback: ",
        )

    def test_polluted_git_env_vars_are_stripped(self) -> None:
        other = init_repo(self.tmp / "other_repo")
        write_and_commit(other, {"quint/pachinko.qnt": "other\n"}, "other quint")
        env_overrides = {
            "GIT_DIR": str(other / ".git"),
            "GIT_INDEX_FILE": str(self.tmp / "nonexistent-index"),
            "GIT_WORK_TREE": str(other),
        }
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD", env_overrides=env_overrides),
            "false",
            "quint-needed: no changed paths",
        )
        (self.repo / "quint").mkdir()
        (self.repo / "quint" / "pachinko.qnt").write_text("local\n", encoding="utf-8")
        self.assert_verdict(
            run_classifier(self.repo, "tree", "HEAD", env_overrides=env_overrides),
            "true",
            "quint-needed: model input quint/pachinko.qnt",
        )

    def test_index_file_bytes_unchanged_after_run(self) -> None:
        index_path = self.repo / ".git" / "index"
        readme = self.repo / "README.md"
        st = readme.stat()
        # Bump mtime so an unguarded git diff would refresh the stat cache in .git/index.
        os.utime(readme, (st.st_atime + 10, st.st_mtime + 10))
        before = index_path.read_bytes()

        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                self.assert_verdict(
                    run_classifier(self.repo, mode, "HEAD"),
                    "false",
                    "quint-needed: all 1 paths skipped (1 ci-exempt, 0 deferred to CI)",
                )
                self.assertEqual(
                    index_path.read_bytes(),
                    before,
                    f".git/index bytes changed in {mode} mode",
                )

    def test_missing_unknown_mode_and_bad_revs_fallback_true(self) -> None:
        missing = "0" * 40
        cases = (
            (),
            ("HEAD",),
            ("branch",),
            ("", "HEAD"),
            ("bogus", "HEAD"),
            ("branch", ""),
            ("tree", ""),
            ("branch", "--help"),
            ("tree", "-v"),
            ("branch", missing),
            ("tree", missing),
            ("branch", "HEAD", str(CI_LIST), str(LOCAL_LIST), "extra"),
        )
        for args in cases:
            with self.subTest(args=args):
                proc = run_classifier(self.repo, *args, ci_list=None, local_list=None)
                self.assert_verdict(proc, "true", "quint-needed: fallback: ")

    def test_outside_repo_and_subdirectory_fallback_true(self) -> None:
        outside = self.tmp / "not-a-repo"
        outside.mkdir()
        self.assert_verdict(
            run_classifier(outside, "branch", "HEAD"),
            "true",
            "quint-needed: fallback: ",
        )
        sub = self.repo / "docs"
        sub.mkdir()
        self.assert_verdict(
            run_classifier(sub, "branch", "HEAD"),
            "true",
            "quint-needed: fallback: ",
        )

    def test_malformed_local_lists_and_runtime_overlap_fallback_true(self) -> None:
        write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        missing = self.tmp / "missing.txt"
        self.assert_verdict(
            run_classifier(self.repo, "branch", self.base, ci_list=missing),
            "true",
            "quint-needed: fallback: ",
        )
        self.assert_verdict(
            run_classifier(self.repo, "branch", self.base, local_list=missing),
            "true",
            "quint-needed: fallback: ",
        )

        bad_local: dict[str, bytes] = {
            "empty": b"",
            "missing_defer": b"[run-local]\nquint/**\n",
            "missing_run": b"[defer-to-ci]\nJustfile\n",
            "empty_run": b"[run-local]\n\n[defer-to-ci]\nJustfile\n",
            "empty_defer": b"[run-local]\nquint/**\n[defer-to-ci]\n",
            "dup_section": b"[run-local]\nquint/**\n[run-local]\ntools/quint/**\n[defer-to-ci]\nJustfile\n",
            "unknown_section": b"[run-local]\nquint/**\n[other]\nJustfile\n[defer-to-ci]\npixi.lock\n",
            "before_section": b"Justfile\n[run-local]\nquint/**\n[defer-to-ci]\npixi.lock\n",
            "bare_globstar": b"[run-local]\n**\n[defer-to-ci]\nJustfile\n",
            "single_star": b"[run-local]\nquint/*\n[defer-to-ci]\nJustfile\n",
            "leading_slash": b"[run-local]\n/quint/**\n[defer-to-ci]\nJustfile\n",
            "trailing_slash": b"[run-local]\nquint/\n[defer-to-ci]\nJustfile\n",
            "dotdot": b"[run-local]\n../quint/**\n[defer-to-ci]\nJustfile\n",
            "leading_space": b"[run-local]\n quint/**\n[defer-to-ci]\nJustfile\n",
            "crlf": b"[run-local]\r\nquint/**\r\n[defer-to-ci]\r\nJustfile\r\n",
            "nul_byte": b"[run-local]\nquint/**\x00\n[defer-to-ci]\nJustfile\n",
            "comment_ls": "# c\u2028x\n[run-local]\nquint/**\n[defer-to-ci]\nJustfile\n".encode("utf-8"),
            "comment_vt": b"# c\x0bx\n[run-local]\nquint/**\n[defer-to-ci]\nJustfile\n",
            "overlap_ci_defer_exact": b"[run-local]\nquint/**\n[defer-to-ci]\nREADME.md\n",
            "overlap_ci_defer_dir": b"[run-local]\nquint/**\n[defer-to-ci]\ndocs/sub/**\n",
            "overlap_ci_run": b"[run-local]\ndocs/specs/**\n[defer-to-ci]\nJustfile\n",
            "overlap_run_defer": b"[run-local]\nquint/**\n[defer-to-ci]\nquint/verify.txt\n",
        }
        for name, content in bad_local.items():
            with self.subTest(case=name):
                bad_file = self.tmp / f"local_{name}.txt"
                bad_file.write_bytes(content)
                self.assert_verdict(
                    run_classifier(self.repo, "branch", self.base, local_list=bad_file),
                    "true",
                    "quint-needed: fallback: ",
                )

    def test_stub_git_failures_verify_ignore_submodules_none(self) -> None:
        write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)

        for subcmd in ("diff", "ls-files"):
            with self.subTest(fail_subcmd=subcmd):
                stub_dir = self.tmp / f"stub_{subcmd}"
                stub_dir.mkdir()
                args_log = self.tmp / f"args_{subcmd}.txt"
                stub_git = stub_dir / "git"
                stub_git.write_text(
                    "#!/bin/sh\n"
                    "for arg in \"$@\"; do\n"
                    f"  if [ \"$arg\" = \"{subcmd}\" ]; then\n"
                    f"    printf '%s\\n' \"$@\" > '{args_log}'\n"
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
                    "branch",
                    self.base,
                    env_overrides={"PATH": f"{stub_dir}:{orig_path}"},
                )
                self.assert_verdict(proc, "true", "quint-needed: fallback: ")
                logged = args_log.read_text(encoding="utf-8").splitlines()
                if subcmd == "diff":
                    self.assertIn("--ignore-submodules=none", logged)

    def test_stderr_escapes_line_separators(self) -> None:
        cases = (
            ("mode_lf", ("branch\nverify-quint=false", "HEAD")),
            ("mode_ls", ("branch\u2028extra", "HEAD")),
            ("rev_lf", ("tree", "bad\nrev")),
            ("rev_vt", ("tree", "bad\x0brev")),
            ("rev_nel", ("tree", "bad\u0085rev")),
            ("rev_ps", ("tree", "bad\u2029rev")),
        )
        for name, args in cases:
            with self.subTest(case=name):
                proc = run_classifier(self.repo, *args)
                self.assert_verdict(proc, "true", "quint-needed: fallback: ")

    def test_committed_quint_edit_reverted_in_index_and_worktree_still_true(self) -> None:
        # Commit an edit to quint/verify.txt, then stage and check out the old version.
        # Both `--cached REF` and worktree `REF` diffs drop the path while HEAD still holds it.
        base = write_and_commit(
            self.repo,
            {"quint/verify.txt": "pachinko_walk max-steps=5\n"},
            "add verify.txt",
        )
        write_and_commit(
            self.repo,
            {"quint/verify.txt": "pachinko_walk max-steps=6\n"},
            "raise bound",
        )
        run_git(self.repo, "checkout", base, "--", "quint/verify.txt")
        self.assertEqual(run_git(self.repo, "diff", "--cached", "--name-only", base), "")
        self.assertEqual(run_git(self.repo, "diff", "--name-only", base), "")

        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                self.assert_verdict(
                    run_classifier(self.repo, mode, base),
                    "true",
                    "quint-needed: model input quint/verify.txt",
                )

    def test_unborn_head_fallback_true(self) -> None:
        # Fresh git init with no commits (unborn HEAD).
        empty = self.tmp / "unborn"
        empty.mkdir()
        run_git(empty, "init", "-b", "main")
        for mode in ("branch", "tree"):
            with self.subTest(repo="empty", mode=mode):
                self.assert_verdict(
                    run_classifier(empty, mode, "HEAD"),
                    "true",
                    "quint-needed: fallback: ",
                )

        # Orphan branch with unborn HEAD while self.base is still a valid commit.
        run_git(self.repo, "checkout", "--orphan", "unborn-branch")
        run_git(self.repo, "rm", "-rf", ".")
        for mode in ("branch", "tree"):
            with self.subTest(repo="orphan", mode=mode):
                self.assert_verdict(
                    run_classifier(self.repo, mode, self.base),
                    "true",
                    "quint-needed: fallback: ",
                )

    def test_invalid_ci_list_content_fallback_true(self) -> None:
        write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        bad_ci_lists: dict[str, bytes] = {
            "empty": b"",
            "crlf": b"docs/**\r\n",
            "bare_globstar": b"**\n",
            "single_star": b"docs/*\n",
            "nul_byte": b"docs/**\x00\n",
            "comment_ls": "# c\u2028x\ndocs/**\n".encode("utf-8"),
        }
        for name, content in bad_ci_lists.items():
            bad_file = self.tmp / f"ci_{name}.txt"
            bad_file.write_bytes(content)
            for mode in ("branch", "tree"):
                with self.subTest(case=name, mode=mode):
                    self.assert_verdict(
                        run_classifier(self.repo, mode, self.base, ci_list=bad_file),
                        "true",
                        "quint-needed: fallback: ",
                    )

    def test_zero_exit_git_diff_without_trailing_nul_fallback_true(self) -> None:
        write_and_commit(self.repo, {"docs/a.md": "doc\n"}, "doc")
        real_git = shutil.which("git")
        self.assertIsNotNone(real_git)
        stub_dir = self.tmp / "stub_non_nul"
        stub_dir.mkdir()
        stub_git = stub_dir / "git"
        stub_git.write_text(
            "#!/bin/sh\n"
            'for arg in "$@"; do\n'
            '  if [ "$arg" = "diff" ]; then\n'
            "    printf 'docs/a.md'\n"
            "    exit 0\n"
            "  fi\n"
            "done\n"
            f"exec '{real_git}' \"$@\"\n",
            encoding="utf-8",
        )
        stub_git.chmod(stub_git.stat().st_mode | stat.S_IXUSR)
        orig_path = os.environ.get("PATH", "")
        for mode in ("branch", "tree"):
            with self.subTest(mode=mode):
                self.assert_verdict(
                    run_classifier(
                        self.repo,
                        mode,
                        self.base,
                        env_overrides={"PATH": f"{stub_dir}:{orig_path}"},
                    ),
                    "true",
                    "quint-needed: fallback: ",
                )


if __name__ == "__main__":
    unittest.main()
