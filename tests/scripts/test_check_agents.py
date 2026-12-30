"""Unit tests for `scripts/check_agents.py`.

Each test constructs an isolated temporary Git repository. When a real `just`
binary is available (in `.pixi/envs/default/bin/just` or on `PATH`), every test
runs `just --dump --dump-format json` against it directly. When `just` is not
installed in a minimal sandbox, a small Python shim reproducing `just 1.59.0`
JSON dump output is used instead so the subprocess path still runs.
"""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

import check_agents  # noqa: E402


FAKE_JUST_SCRIPT = textwrap.dedent(
    r"""
    #!{python}
    import json
    from pathlib import Path
    import re
    import sys

    if sys.argv[1:] != ["--dump", "--dump-format", "json"]:
        sys.stderr.write("fake just only supports --dump --dump-format json\n")
        raise SystemExit(2)

    lines = Path("Justfile").read_text(encoding="utf-8").splitlines()
    recipes = {{}}
    pending_attrs = []
    pending_comment = None

    for raw in lines:
        stripped = raw.strip()
        if not stripped:
            pending_attrs = []
            pending_comment = None
            continue
        if stripped.startswith("#"):
            pending_comment = stripped[1:].strip()
            continue
        if stripped.startswith("[") and stripped.endswith("]"):
            inner = stripped[1:-1].strip()
            if inner == "private":
                pending_attrs.append("private")
            else:
                match = re.match(r"^(doc|group)\((['\"])(.*)\2\)$", inner)
                if match is not None:
                    pending_attrs.append({{match.group(1): match.group(3)}})
            continue
        match = re.match(
            r"^([A-Za-z_][A-Za-z0-9_-]*)(?:[ \t]+[^:\n]*)?:(?!=)", raw
        )
        if match is not None and not raw[0].isspace():
            name = match.group(1)
            if name not in {{"set", "export", "alias", "import", "mod"}}:
                doc_val = pending_comment
                for attr in pending_attrs:
                    if isinstance(attr, dict) and "doc" in attr:
                        doc_val = attr["doc"]
                is_private = name.startswith("_") or "private" in pending_attrs
                recipes[name] = {{
                    "attributes": pending_attrs,
                    "doc": doc_val,
                    "name": name,
                    "private": is_private,
                }}
            pending_attrs = []
            pending_comment = None

    print(json.dumps({{"aliases": {{}}, "recipes": recipes}}))
    """
).lstrip("\n")


def find_real_just() -> str | None:
    local_just = REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "just"
    if local_just.is_file() and os.access(local_just, os.X_OK):
        return str(local_just)
    return shutil.which("just")


def write_file(root: Path, rel: str, content: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def build_valid_repo(root: Path) -> None:
    subprocess.run(
        ["git", "init", "-q"],
        cwd=root,
        check=True,
    )
    write_file(root, ".gitignore", "ai_tmp/\n.claude/*\n!.claude/skills/\n")
    write_file(
        root,
        "AGENTS.md",
        textwrap.dedent(
            """\
            # Repository instructions

            Run `just --list` to see recipes and `just check` before finishing.
            Put scratch notes in `ai_tmp/` and read `docs/guide.md`.
            """
        ),
    )
    write_file(root, "CLAUDE.md", "@AGENTS.md\n")
    write_file(
        root,
        "Justfile",
        textwrap.dedent(
            """\
            [group('gate')]
            [doc('Run all checks')]
            check:
                @true

            [group('setup')]
            [group('network')]
            [doc('Sync dependencies from lockfiles')]
            sync:
                @true

            _helper:
                @true

            [private]
            hidden:
                @true
            """
        ),
    )
    write_file(
        root,
        "README.md",
        "Run just once, then run `just check` or `just <recipe>`.\n",
    )
    write_file(
        root,
        "CONTRIBUTING.md",
        "```sh\njust sync\njust check\n```\n",
    )
    write_file(
        root,
        "docs/guide.md",
        "See `just check`.\n",
    )
    write_file(
        root,
        "docs/decisions/0001-historical.md",
        "Historical decision naming `just removed-old-recipe`.\n",
    )
    write_file(
        root,
        "crates/libpachinko/README.md",
        "Run `just check` from the root.\n",
    )
    skill_fm = "---\nname: demo\ndescription: Run a demo skill workflow.\n---\n"
    write_file(
        root,
        ".agents/skills/demo/SKILL.md",
        f"{skill_fm}\n# Demo\n\nRun `just check`.\n",
    )
    bridge = (
        f"{skill_fm}\n"
        "Follow `../../../.agents/skills/demo/SKILL.md`. "
        "That file is canonical and this bridge adds nothing to it.\n"
    )
    write_file(root, ".claude/skills/demo/SKILL.md", bridge)
    write_file(root, ".codex/skills/demo/SKILL.md", bridge)


class CheckAgentsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="test-check-agents-")
        self.base = Path(self._tmp.name)
        self.root = self.base / "repo"
        self.root.mkdir()
        build_valid_repo(self.root)

        real_just = find_real_just()
        if real_just is not None:
            self.just_bin = real_just
        else:
            shim = self.base / "just"
            shim.write_text(
                FAKE_JUST_SCRIPT.format(python=sys.executable),
                encoding="utf-8",
            )
            shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
            self.just_bin = str(shim)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_check(self) -> list[str]:
        return check_agents.check_repository(self.root, just_bin=self.just_bin)

    def test_passing_tree(self) -> None:
        self.assertEqual(self.run_check(), [])

    def test_agents_md_word_limit(self) -> None:
        words = " ".join(["word"] * 301)
        write_file(self.root, "AGENTS.md", f"{words}\n")
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("AGENTS.md", errors[0])
        self.assertIn("301", errors[0])

    def test_claude_md_exact_content(self) -> None:
        write_file(self.root, "CLAUDE.md", "@AGENTS.md\nExtra rule.\n")
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("CLAUDE.md", errors[0])
        self.assertIn("put the rule in a check, or in AGENTS.md", errors[0])

    def test_forbidden_second_instruction_files(self) -> None:
        forbidden = [
            "CODEX.md",
            "GEMINI.md",
            ".cursorrules",
            ".cursor/rules.md",
            ".windsurfrules",
            ".github/copilot-instructions.md",
            ".github/instructions/extra.md",
            ".claude/rules/extra.md",
            ".agents/rules/extra.md",
            "crates/libpachinko/AGENTS.md",
            "docs/CLAUDE.md",
        ]
        for rel in forbidden:
            write_file(self.root, rel, "# extra\n")
        errors = self.run_check()
        self.assertEqual(len(errors), len(forbidden))
        for rel in forbidden:
            matching = [e for e in errors if e.startswith(f"{rel}:")]
            self.assertEqual(len(matching), 1, f"missing violation for {rel}: {errors}")
            self.assertIn("put the rule in a check, or in AGENTS.md", matching[0])

    def test_unknown_just_recipe_in_span_and_fence(self) -> None:
        write_file(
            self.root,
            "docs/guide.md",
            "Prose saying just once is fine.\n"
            "Bad span: `just does-not-exist`.\n"
            "```sh\njust also-missing\n```\n",
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("docs/guide.md:2:" in e and "does-not-exist" in e for e in errors))
        self.assertTrue(any("docs/guide.md:4:" in e and "also-missing" in e for e in errors))

    def test_unknown_just_recipe_in_crate_readme_and_skill(self) -> None:
        write_file(
            self.root,
            "crates/libpachinko/README.md",
            "Run `just nonexistent`.\n",
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("crates/libpachinko/README.md:1:", errors[0])

    def test_missing_path_in_agents_md(self) -> None:
        write_file(
            self.root,
            "AGENTS.md",
            "Read `docs/no-such-file.md` and run `just check`.\n",
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("AGENTS.md:1:", errors[0])
        self.assertIn("docs/no-such-file.md", errors[0])

    def test_justfile_missing_doc_attribute(self) -> None:
        write_file(
            self.root,
            "Justfile",
            textwrap.dedent(
                """\
                # Comment only, no doc attribute
                [group('gate')]
                check:
                    @true

                [group('setup')]
                [group('network')]
                [doc('Sync dependencies')]
                sync:
                    @true
                """
            ),
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("Justfile:3:", errors[0])
        self.assertIn("check", errors[0])
        self.assertIn("[doc('...')]", errors[0])

    def test_justfile_doc_too_long(self) -> None:
        long_doc = "x" * 90
        write_file(
            self.root,
            "Justfile",
            textwrap.dedent(
                f"""\
                [group('gate')]
                [doc('{long_doc}')]
                check:
                    @true

                [group('setup')]
                [group('network')]
                [doc('Sync dependencies')]
                sync:
                    @true
                """
            ),
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn("90 characters", errors[0])

    def test_justfile_wrong_group_count(self) -> None:
        write_file(
            self.root,
            "Justfile",
            textwrap.dedent(
                """\
                [group('network')]
                [doc('Network only without primary group')]
                check:
                    @true

                [group('setup')]
                [group('develop')]
                [doc('Two primary groups')]
                sync:
                    @true
                """
            ),
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("check" in e and "0 primary group" in e for e in errors))
        self.assertTrue(any("sync" in e and "2 primary group" in e for e in errors))

    def test_skill_name_mismatch_and_empty_description(self) -> None:
        fm = "---\nname: wrong-name\ndescription: \"\"\n---\n"
        write_file(self.root, ".agents/skills/demo/SKILL.md", f"{fm}\nBody.\n")
        bridge = (
            f"{fm}\n"
            "Follow `../../../.agents/skills/demo/SKILL.md`. "
            "That file is canonical and this bridge adds nothing to it.\n"
        )
        write_file(self.root, ".claude/skills/demo/SKILL.md", bridge)
        write_file(root=self.root, rel=".codex/skills/demo/SKILL.md", content=bridge)
        errors = self.run_check()
        self.assertEqual(len(errors), 2)
        self.assertTrue(any("wrong-name" in e for e in errors))
        self.assertTrue(any("empty 'description'" in e for e in errors))

    def test_skill_bridge_mismatch(self) -> None:
        write_file(
            self.root,
            ".claude/skills/demo/SKILL.md",
            "---\nname: demo\ndescription: Run a demo skill workflow.\n---\n\nExtra text.\n",
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn(".claude/skills/demo/SKILL.md", errors[0])

    def test_orphan_bridge_when_skill_directory_removed(self) -> None:
        shutil.rmtree(self.root / ".agents/skills/demo")
        errors = self.run_check()
        self.assertEqual(len(errors), 2)
        self.assertTrue(any(".claude/skills/demo/SKILL.md" in e and "orphan bridge" in e for e in errors))
        self.assertTrue(any(".codex/skills/demo/SKILL.md" in e and "orphan bridge" in e for e in errors))

    def test_repo_gitignore_only_ignores_git_info_exclude(self) -> None:
        # Putting .claude/ in .git/info/exclude must NOT hide a bad bridge.
        write_file(self.root, ".git/info/exclude", ".claude/\n")
        write_file(
            self.root,
            ".claude/skills/demo/SKILL.md",
            "---\nname: demo\ndescription: Run a demo skill workflow.\n---\n\nBroken.\n",
        )
        errors = self.run_check()
        self.assertEqual(len(errors), 1)
        self.assertIn(".claude/skills/demo/SKILL.md", errors[0])

    def test_reports_all_violations_at_once(self) -> None:
        write_file(self.root, "CODEX.md", "nope\n")
        write_file(self.root, "CLAUDE.md", "wrong\n")
        write_file(self.root, "AGENTS.md", "Missing `docs/nope.md`.\n")
        errors = self.run_check()
        self.assertGreaterEqual(len(errors), 3)

    def test_cli_exit_codes(self) -> None:
        env = dict(os.environ)
        env["PATH"] = f"{Path(self.just_bin).parent}{os.pathsep}{env.get('PATH', '')}"
        ok = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts/check_agents.py"), str(self.root)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)

        write_file(self.root, "CODEX.md", "nope\n")
        bad = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts/check_agents.py"), str(self.root)],
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(bad.returncode, 1)
        self.assertIn("CODEX.md", bad.stderr)


if __name__ == "__main__":
    unittest.main()
