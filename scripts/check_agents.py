"""Validate agent instructions, skill bridges, Justfile metadata, and recipe links.

Replaces `bg-validate-agents` for `just check-agents` and `validate-agents`.
"""

from __future__ import annotations

import json, os, re, shutil, subprocess, sys
from pathlib import Path
from typing import Any

MAX_WORDS, MAX_DOC, CLAUDE_TEXT = 300, 90, "@AGENTS.md\n"
PRIMARY_GROUPS = frozenset({"setup", "develop", "gate", "report"})
PROVIDERS = ("claude", "codex")
FORBIDDEN_FILES = frozenset({"CODEX.md", "GEMINI.md", ".cursorrules", ".windsurfrules", ".github/copilot-instructions.md"})
FORBIDDEN_DIRS = (Path(".cursor"), Path(".github/instructions"), Path(".claude/rules"), Path(".agents/rules"))
PATH_SUFFIXES = frozenset({".allium", ".json", ".jsonc", ".lock", ".md", ".py", ".rs", ".sh", ".svg", ".toml", ".txt", ".yaml", ".yml"})
ROOT_FILES = frozenset({"Dockerfile", "Justfile", "LICENSE"})
SPAN_RE = re.compile(r"`([^`]+)`")
JUST_RE = re.compile(r"(?<![A-Za-z0-9_./-])just[ \t]+([A-Za-z_][A-Za-z0-9_-]*)")


def iter_code(text: str):
    """Yield `(lineno, in_fence, text)` for fenced lines and single-backtick spans."""
    in_fence = False
    for lineno, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            yield lineno, True, line
        else:
            for match in SPAN_RE.finditer(line):
                yield lineno, False, match.group(1)


def versioned_paths(root: Path) -> set[Path]:
    """List paths Git keeps, consulting only this repository's `.gitignore`.

    `--exclude-standard` also reads `.git/info/exclude` and global
    `core.excludesFile`, where ignoring `.claude/` hides skill bridges.
    """
    cmd = ["git", "ls-files", "-z", "--cached", "--others"]
    if (root / ".gitignore").is_file():
        cmd.append("--exclude-from=.gitignore")
    res = subprocess.run(cmd, cwd=root, check=False, capture_output=True)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.decode(errors="replace").strip() or "git ls-files failed")
    return {
        Path(name) for raw in res.stdout.split(b"\0")
        if raw and ((root / (name := os.fsdecode(raw))).exists() or (root / name).is_symlink())
    }


def load_just_dump(root: Path, just_bin: str | None = None) -> dict[str, Any]:
    """Run `just --dump --dump-format json` in `root` and return parsed JSON."""
    local = root / ".pixi" / "envs" / "default" / "bin" / "just"
    binary = just_bin or (str(local) if local.is_file() and os.access(local, os.X_OK) else shutil.which("just"))
    if binary is None:
        raise RuntimeError("just not found in .pixi/envs/default/bin or on PATH; run just initialize")
    res = subprocess.run([binary, "--dump", "--dump-format", "json"], cwd=root, check=False, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"just --dump failed: {(res.stderr or res.stdout).strip()}")
    return json.loads(res.stdout)


def check_instructions(root: Path, paths: set[Path], errors: list[str]) -> None:
    """Check `AGENTS.md`, `CLAUDE.md`, and forbid second instruction files."""
    agents = root / "AGENTS.md"
    if agents.is_symlink() or not agents.is_file():
        errors.append(f"AGENTS.md: missing; create AGENTS.md with at most {MAX_WORDS} words")
    else:
        words = len(agents.read_text(encoding="utf-8").split())
        if words > MAX_WORDS:
            errors.append(f"AGENTS.md: has {words} words (limit {MAX_WORDS}); move rules into checks or cut prose")

    claude = root / "CLAUDE.md"
    if claude.is_symlink() or not claude.is_file() or claude.read_text(encoding="utf-8") != CLAUDE_TEXT:
        errors.append("CLAUDE.md: must be exactly '@AGENTS.md\\n'; put the rule in a check, or in AGENTS.md")

    hits = {
        rel.as_posix()
        for rel in paths
        if rel.as_posix() in FORBIDDEN_FILES
        or any(d in rel.parents for d in FORBIDDEN_DIRS)
        or (rel.name in {"AGENTS.md", "CLAUDE.md"} and rel.parent != Path("."))
    }
    # `.gitignore` ignores `.claude/*`, which would otherwise hide `.claude/rules/`.
    claude_rules = root / ".claude" / "rules"
    if claude_rules.exists():
        items = [claude_rules] if claude_rules.is_file() or claude_rules.is_symlink() else claude_rules.rglob("*")
        hits.update(p.relative_to(root).as_posix() for p in items if p.is_file() or p.is_symlink())
    for posix in sorted(hits):
        errors.append(f"{posix}: forbidden second instruction file; put the rule in a check, or in AGENTS.md")


def check_agents_paths(root: Path, errors: list[str]) -> None:
    """Check every repository path in a code span in `AGENTS.md` exists or is gitignored."""
    agents = root / "AGENTS.md"
    if agents.is_symlink() or not agents.is_file():
        return
    for lineno, in_fence, span in iter_code(agents.read_text(encoding="utf-8")):
        if in_fence or not span or any(c.isspace() for c in span) or span.startswith(("-", "@", "#", "$", "<", "http://", "https://")):
            continue
        if "/" not in span and span not in ROOT_FILES and Path(span).suffix not in PATH_SUFFIXES:
            continue
        target = root / span.rstrip("/")
        if target.exists():
            continue
        ign = subprocess.run(
            ["git", "-c", "core.excludesFile=/dev/null", "check-ignore", "-q", "--no-index", span],
            cwd=root,
            check=False,
        )
        if ign.returncode != 0:
            errors.append(f"AGENTS.md:{lineno}: path '{span}' does not exist; update or remove it in AGENTS.md")


def is_recipe_doc(rel: Path) -> bool:
    posix = rel.as_posix()
    if posix in {"AGENTS.md", "README.md", "CONTRIBUTING.md"}:
        return True
    p = rel.parts
    return rel.suffix == ".md" and (
        (len(p) >= 3 and p[0] == ".agents" and p[1] == "skills")
        or (len(p) >= 2 and p[0] == "docs" and not (len(p) >= 3 and p[1] == "decisions"))
        or (len(p) == 3 and p[0] == "crates" and p[2] == "README.md")
    )


def check_just(paths: set[Path], root: Path, dump: dict[str, Any], errors: list[str]) -> None:
    """Check Justfile public recipe metadata and `just <recipe>` mentions in docs."""
    recipes: dict[str, Any] = dump["recipes"]
    public = {k for k, v in recipes.items() if not v.get("private", False)} | set(dump.get("aliases", {}))

    for name in sorted(recipes):
        info = recipes[name]
        if info.get("private", False):
            continue
        attrs = info.get("attributes", [])
        doc = info.get("doc")
        has_doc = any(isinstance(a, dict) and "doc" in a for a in attrs)
        if not has_doc or not isinstance(doc, str) or not doc.strip():
            errors.append(f"Justfile: recipe '{name}' is missing [doc('...')]; add one under {MAX_DOC} characters")
        elif len(doc) >= MAX_DOC:
            errors.append(f"Justfile: recipe '{name}' doc is {len(doc)} chars (limit {MAX_DOC - 1}); shorten [doc('...')]")
        groups = [a["group"] for a in attrs if isinstance(a, dict) and isinstance(a.get("group"), str)]
        bad_groups = [g for g in groups if g not in PRIMARY_GROUPS and g != "network"]
        for g in bad_groups:
            errors.append(f"Justfile: recipe '{name}' has unknown group '{g}'; use setup, develop, gate, report, or network")
        primary = [g for g in groups if g in PRIMARY_GROUPS]
        if len(primary) != 1:
            errors.append(f"Justfile: recipe '{name}' has {len(primary)} primary group(s); assign exactly one of setup, develop, gate, report")

    for rel in sorted(p for p in paths if is_recipe_doc(p) and (root / p).is_file()):
        for lineno, _, text in iter_code((root / rel).read_text(encoding="utf-8")):
            for match in JUST_RE.finditer(text):
                name = match.group(1)
                if name not in public:
                    errors.append(f"{rel.as_posix()}:{lineno}: unknown recipe 'just {name}'; add it to Justfile or fix the command")


def check_skills(root: Path, paths: set[Path], errors: list[str]) -> None:
    """Check skills under `.agents/skills/` and their `.claude`/`.codex` bridges."""
    canonical: set[str] = set()
    for rel in sorted(paths):
        p = rel.parts
        if len(p) >= 2 and p[0] == ".agents" and p[1] == "skills":
            if len(p) == 4 and p[3] == "SKILL.md":
                canonical.add(p[2])
            else:
                errors.append(f"{rel.as_posix()}: unexpected file under .agents/skills/; keep only <name>/SKILL.md")

    for prov in PROVIDERS:
        for rel in sorted(paths):
            p = rel.parts
            if len(p) >= 2 and p[0] == f".{prov}" and p[1] == "skills":
                if len(p) != 4 or p[3] != "SKILL.md" or p[2] not in canonical:
                    errors.append(f"{rel.as_posix()}: orphan or unexpected bridge; delete it or restore .agents/skills/{p[2]}/SKILL.md")

    for name in sorted(canonical):
        rel = Path(".agents/skills") / name / "SKILL.md"
        full = root / rel
        lines = full.read_text(encoding="utf-8").splitlines()
        if not lines or lines[0] != "---" or "---" not in lines[1:]:
            errors.append(f"{rel.as_posix()}: missing YAML frontmatter; add name and description")
            continue
        end = lines.index("---", 1)
        fm_lines = lines[1:end]
        fields = {k.strip(): v.strip() for line in fm_lines if ":" in line for k, v in [line.split(":", 1)]}
        if fields.get("name") != name:
            errors.append(f"{rel.as_posix()}: frontmatter name {fields.get('name')!r} must equal directory {name!r}")
        if not fields.get("description", "").strip("\"' "):
            errors.append(f"{rel.as_posix()}: missing or empty description in frontmatter; add a description")
        expected = "---\n" + "\n".join(fm_lines) + "\n---\n\n" + f"Follow `../../../.agents/skills/{name}/SKILL.md`. That file is canonical and this bridge adds nothing to it.\n"
        for prov in PROVIDERS:
            brel = Path(f".{prov}/skills") / name / "SKILL.md"
            bpath = root / brel
            if brel not in paths or bpath.is_symlink() or not bpath.is_file() or bpath.read_text(encoding="utf-8") != expected:
                errors.append(f"{brel.as_posix()}: missing or mismatched bridge; match {rel.as_posix()} frontmatter and exact pointer sentence")


def check_repository(root: Path, *, just_bin: str | None = None) -> list[str]:
    """Run every check against `root` and return all violations."""
    errors: list[str] = []
    paths = versioned_paths(root)
    dump = load_just_dump(root, just_bin)
    check_instructions(root, paths, errors)
    check_agents_paths(root, errors)
    check_just(paths, root, dump, errors)
    check_skills(root, paths, errors)
    return errors


def main() -> int:
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], check=False, capture_output=True, text=True)
        if top.returncode != 0:
            raise RuntimeError(top.stderr.strip() or "not inside a git repository")
        errors = check_repository(Path(top.stdout.strip()).resolve())
    except RuntimeError as exc:
        print(f"check-agents: {exc}", file=sys.stderr)
        return 1
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        print(f"check-agents: {len(errors)} violation(s) found", file=sys.stderr)
        return 1
    print("check-agents: all checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
