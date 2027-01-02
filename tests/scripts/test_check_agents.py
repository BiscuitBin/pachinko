"""Unit tests for `scripts/check_agents.py`."""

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

FAKE_JUST = textwrap.dedent(
    r"""
    #!{python}
    import json, re, sys
    from pathlib import Path
    recipes, attrs, comment = {{}}, [], None
    for raw in Path("Justfile").read_text(encoding="utf-8").splitlines():
        s = raw.strip()
        if not s:
            attrs, comment = [], None
        elif s.startswith("#"):
            comment = s[1:].strip()
        elif s.startswith("[") and s.endswith("]"):
            inner = s[1:-1].strip()
            if inner == "private":
                attrs.append("private")
            elif (m := re.match(r"^(doc|group)\((['\"])(.*)\2\)$", inner)):
                attrs.append({{m.group(1): m.group(3)}})
        elif (m := re.match(r"^([A-Za-z_][A-Za-z0-9_-]*)(?:[ \t]+[^:\n]*)?:(?!=)", raw)):
            name = m.group(1)
            if name not in {{"set", "export", "alias", "import", "mod"}}:
                doc = next((a["doc"] for a in attrs if isinstance(a, dict) and "doc" in a), comment)
                recipes[name] = {{"attributes": attrs, "doc": doc, "name": name, "private": name.startswith("_") or "private" in attrs}}
            attrs, comment = [], None
    print(json.dumps({{"aliases": {{}}, "recipes": recipes}}))
    """
).lstrip("\n")

VALID_JUSTFILE = textwrap.dedent("""\
    [group('gate')]
    [doc('Run all checks')]
    check:
        @true

    [group('setup')]
    [group('network')]
    [doc('Sync lockfiles')]
    sync:
        @true

    _helper:
        @true
""")


def write(root: Path, rel: str, text: str) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def make_repo(root: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    write(root, ".gitignore", "ai_tmp/\n.claude/*\n!.claude/skills/\n")
    write(root, "AGENTS.md", "Run `just --list` and `just check`. Put scratch in `ai_tmp/` and read `docs/guide.md`.\n")
    write(root, "CLAUDE.md", "@AGENTS.md\n")
    write(root, "Justfile", VALID_JUSTFILE)
    write(root, "README.md", "Run just once, then `just check` or `just <recipe>`.\n")
    write(root, "CONTRIBUTING.md", "```sh\njust sync\n```\n")
    write(root, "docs/guide.md", "See `just check`.\n")
    write(root, "docs/decisions/0001.md", "Old `just deleted-recipe`.\n")
    write(root, "crates/libpachinko/README.md", "Run `just check`.\n")
    fm = "---\nname: demo\ndescription: Run demo skill.\n---\n"
    bridge = f"{fm}\nFollow `../../../.agents/skills/demo/SKILL.md`. That file is canonical and this bridge adds nothing to it.\n"
    write(root, ".agents/skills/demo/SKILL.md", f"{fm}\nRun `just check`.\n")
    write(root, ".claude/skills/demo/SKILL.md", bridge)
    write(root, ".codex/skills/demo/SKILL.md", bridge)


class CheckAgentsTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory(prefix="test-check-agents-")
        base = Path(self._tmp.name)
        self.root = base / "repo"
        self.root.mkdir()
        make_repo(self.root)
        local = REPO_ROOT / ".pixi" / "envs" / "default" / "bin" / "just"
        real = str(local) if local.is_file() and os.access(local, os.X_OK) else shutil.which("just")
        if real:
            self.just_bin = real
        else:
            shim = base / "just"
            shim.write_text(FAKE_JUST.format(python=sys.executable), encoding="utf-8")
            shim.chmod(shim.stat().st_mode | stat.S_IXUSR)
            self.just_bin = str(shim)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def check(self) -> list[str]:
        return check_agents.check_repository(self.root, just_bin=self.just_bin)

    def test_passing_tree(self) -> None:
        self.assertEqual(self.check(), [])

    def test_failing_rules(self) -> None:
        cases = [
            ("agents-word-limit", lambda r: write(r, "AGENTS.md", " ".join(["w"] * 301) + "\n"), "301 words"),
            ("claude-md-content", lambda r: write(r, "CLAUDE.md", "@AGENTS.md\nextra\n"), "CLAUDE.md:"),
            ("missing-path", lambda r: write(r, "AGENTS.md", "See `docs/nope.md`.\n"), "AGENTS.md:1:"),
            ("bad-span-recipe", lambda r: write(r, "docs/guide.md", "Just once: `just missing`.\n"), "docs/guide.md:1:"),
            ("bad-fence-recipe", lambda r: write(r, "CONTRIBUTING.md", "```sh\njust missing\n```\n"), "CONTRIBUTING.md:2:"),
            ("bad-crate-readme-recipe", lambda r: write(r, "crates/libpachinko/README.md", "`just missing`\n"), "crates/libpachinko/README.md:1:"),
            ("bad-gleam-readme-recipe", lambda r: write(r, "gleam/README.md", "`just missing`\n"), "gleam/README.md:1:"),
            ("justfile-missing-doc", lambda r: write(r, "Justfile", "# comment only\n[group('gate')]\ncheck:\n    @true\n[group('setup')]\n[doc('Sync')]\nsync:\n    @true\n"), "missing [doc('...')]"),
            ("justfile-long-doc", lambda r: write(r, "Justfile", f"[group('gate')]\n[doc('{'x' * 90}')]\ncheck:\n    @true\n[group('setup')]\n[doc('Sync')]\nsync:\n    @true\n"), "90 chars"),
            ("justfile-zero-primary-groups", lambda r: write(r, "Justfile", "[group('network')]\n[doc('Check')]\ncheck:\n    @true\n[group('setup')]\n[doc('Sync')]\nsync:\n    @true\n"), "0 primary group"),
            ("justfile-two-primary-groups", lambda r: write(r, "Justfile", "[group('gate')]\n[group('setup')]\n[doc('Check')]\ncheck:\n    @true\n[group('setup')]\n[doc('Sync')]\nsync:\n    @true\n"), "2 primary group"),
            ("skill-name-mismatch", lambda r: write(r, ".agents/skills/demo/SKILL.md", "---\nname: other\ndescription: x\n---\n"), "must equal directory"),
            ("skill-empty-description", lambda r: write(r, ".agents/skills/demo/SKILL.md", "---\nname: demo\ndescription: \"\"\n---\n"), "empty description"),
            ("skill-bridge-mismatch", lambda r: write(r, ".claude/skills/demo/SKILL.md", "wrong\n"), ".claude/skills/demo/SKILL.md:"),
            ("orphan-bridge", lambda r: shutil.rmtree(r / ".agents/skills/demo"), "orphan or unexpected bridge"),
            ("ignores-git-info-exclude", lambda r: (write(r, ".git/info/exclude", ".claude/\n"), write(r, ".claude/skills/demo/SKILL.md", "bad\n")), ".claude/skills/demo/SKILL.md:"),
        ]
        for label, mutate, expected in cases:
            with self.subTest(label):
                with tempfile.TemporaryDirectory(prefix="case-") as td:
                    repo = Path(td)
                    make_repo(repo)
                    mutate(repo)
                    errors = check_agents.check_repository(repo, just_bin=self.just_bin)
                    self.assertTrue(any(expected in e for e in errors), f"{label}: {errors}")

    def test_forbidden_instruction_files(self) -> None:
        forbidden = [
            "CODEX.md", "GEMINI.md", ".cursorrules", ".cursor/r.md",
            ".windsurfrules", ".github/copilot-instructions.md",
            ".github/instructions/r.md",
            ".agents/rules/r.md", "crates/libpachinko/AGENTS.md", "docs/CLAUDE.md",
        ]
        for rel in forbidden:
            write(self.root, rel, "# rule\n")
        errors = self.check()
        self.assertEqual(len(errors), len(forbidden))
        for rel in forbidden:
            with self.subTest(rel):
                self.assertTrue(any(e.startswith(f"{rel}:") and "put the rule in a check, or in AGENTS.md" in e for e in errors))

    def test_cli_exit_codes(self) -> None:
        env = {**os.environ, "PATH": f"{Path(self.just_bin).parent}{os.pathsep}{os.environ.get('PATH', '')}"}
        ok = subprocess.run([sys.executable, str(REPO_ROOT / "scripts/check_agents.py")], cwd=self.root, env=env, capture_output=True, text=True, check=False)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        write(self.root, "CODEX.md", "x\n")
        bad = subprocess.run([sys.executable, str(REPO_ROOT / "scripts/check_agents.py")], cwd=self.root, env=env, capture_output=True, text=True, check=False)
        self.assertEqual(bad.returncode, 1)
        self.assertIn("CODEX.md", bad.stderr)


if __name__ == "__main__":
    unittest.main()
