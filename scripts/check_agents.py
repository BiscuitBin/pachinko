"""Validate agent instructions, skill bridges, Justfile metadata, and recipe links.

Replaces `bg-validate-agents` for the `check-agents` recipe and the
`validate-agents` pre-commit hook. Standard library only; Python 3.12+ / 3.14.

Rules enforced (every violation is reported at once with file, line where
applicable, and remediation):
- `AGENTS.md` exists as a regular file with at most 300 words.
- `CLAUDE.md` exists as a regular file containing exactly `@AGENTS.md\\n`.
- No second instruction file exists (`CODEX.md`, `GEMINI.md`, `.cursorrules`,
  `.cursor/`, `.windsurfrules`, `.github/copilot-instructions.md`,
  `.github/instructions/`, `.claude/rules/`, `.agents/rules/`, or any nested
  `AGENTS.md` or `CLAUDE.md`).
- Every `just <recipe>` inside inline code spans and fenced code blocks in
  `AGENTS.md`, `README.md`, `CONTRIBUTING.md`, `.agents/skills/**`, `docs/**`
  (excluding `docs/decisions/**`), and `crates/*/README.md` names a public
  recipe or alias in `Justfile` (read from `just --dump --dump-format json`).
- Every repository path in an inline code span in `AGENTS.md` exists (or is
  explicitly declared in `.gitignore`, such as `ai_tmp/`).
- Every public recipe in `Justfile` has a `[doc('...')]` string under 90
  characters and exactly one primary `[group('...')]` from `setup`, `develop`,
  `gate`, or `report` (plus optional `network`).
- Every skill in `.agents/skills/<name>/SKILL.md` declares `name` equal to
  `<name>` and a non-empty `description`, and has matching thin bridges in
  `.claude/skills/<name>/SKILL.md` and `.codex/skills/<name>/SKILL.md`. Orphan
  bridges whose canonical skill directory is gone fail.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any

MAX_AGENTS_WORDS = 300
MAX_RECIPE_DOC_LEN = 90
EXPECTED_CLAUDE_MD = "@AGENTS.md\n"
PRIMARY_GROUPS = frozenset({"setup", "develop", "gate", "report"})
NETWORK_GROUP = "network"
BRIDGE_PROVIDERS = ("claude", "codex")

FORBIDDEN_INSTRUCTION_FILES = frozenset({
    "CODEX.md",
    "GEMINI.md",
    ".cursorrules",
    ".windsurfrules",
    ".github/copilot-instructions.md",
})
FORBIDDEN_INSTRUCTION_DIRS = (
    Path(".cursor"),
    Path(".github/instructions"),
    Path(".claude/rules"),
    Path(".agents/rules"),
)

PATH_EXTENSIONS = frozenset({
    ".allium",
    ".json",
    ".jsonc",
    ".lock",
    ".md",
    ".py",
    ".rs",
    ".sh",
    ".svg",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
})
KNOWN_ROOT_FILES = frozenset({"Dockerfile", "Justfile", "LICENSE"})

FENCE_OPEN_RE = re.compile(r"^[ ]{0,3}(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
JUST_RECIPE_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])just[ \t]+([A-Za-z_][A-Za-z0-9_-]*)"
)
JUST_RECIPE_DEF_RE = re.compile(
    r"^([A-Za-z_][A-Za-z0-9_-]*)(?:[ \t]+[^:\n]*)?:(?!=)"
)


@dataclass(frozen=True)
class Frontmatter:
    raw_lines: tuple[str, ...]
    fields: dict[str, tuple[int, str]]


def split_lines(text: str) -> list[str]:
    """Split text on LF (stripping optional CR), preserving 1-to-1 line numbers."""
    if not text:
        return []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def strip_quote_prefix(line: str) -> str:
    """Strip leading Markdown blockquote `>` markers."""
    pos = 0
    n = len(line)
    while pos < n:
        ws_start = pos
        while pos < n and line[pos] == " " and (pos - ws_start) < 3:
            pos += 1
        if pos < n and line[pos] == ">":
            pos += 1
            if pos < n and line[pos] == " ":
                pos += 1
        else:
            pos = ws_start
            break
    return line[pos:]


def iter_code_spans(line: str) -> Iterator[str]:
    """Yield inline code span contents from one Markdown line (CommonMark rules)."""
    n = len(line)
    pos = 0
    while pos < n:
        if line[pos] != "`":
            pos += 1
            continue
        run_end = pos
        while run_end < n and line[run_end] == "`":
            run_end += 1
        tick_len = run_end - pos
        search = run_end
        found = -1
        while search < n:
            if line[search] != "`":
                search += 1
                continue
            close_end = search
            while close_end < n and line[close_end] == "`":
                close_end += 1
            if close_end - search == tick_len:
                found = search
                break
            search = close_end
        if found == -1:
            pos = run_end
            continue
        content = line[run_end:found]
        if (
            len(content) >= 2
            and content[0] == " "
            and content[-1] == " "
            and content.strip(" ")
        ):
            content = content[1:-1]
        yield content
        pos = found + tick_len


def iter_markdown_code(lines: list[str]) -> Iterator[tuple[int, bool, str]]:
    """Yield `(lineno, in_fence, text)` for every fenced line and inline code span."""
    in_fence = False
    marker_char = ""
    marker_len = 0

    for lineno, line in enumerate(lines, 1):
        stripped = strip_quote_prefix(line)
        if in_fence:
            close_re = re.compile(
                rf"^[ ]{{0,3}}{re.escape(marker_char)}{{{marker_len},}}[ \t]*$"
            )
            if close_re.match(stripped) is not None:
                in_fence = False
            else:
                yield lineno, True, line
            continue

        match = FENCE_OPEN_RE.match(stripped)
        if match is not None:
            marker = match.group("marker")
            info = match.group("info")
            if not (marker[0] == "`" and "`" in info):
                in_fence = True
                marker_char = marker[0]
                marker_len = len(marker)
                continue

        for span in iter_code_spans(line):
            yield lineno, False, span


def versioned_paths(root: Path) -> set[Path]:
    """List every path Git would keep, honouring only this repository's `.gitignore`.

    Assistants write their own runtime state into `.claude/` and `.codex/`
    (such as `.claude/settings.local.json`), and a filesystem walk would flag
    that state as unexpected. Deferring to Git lets `.gitignore` exclude local
    tool state while still inspecting every file a reviewer would receive.

    Only this repository's `.gitignore` is consulted, never `--exclude-standard`.
    `--exclude-standard` also reads `.git/info/exclude` and the user's global
    `core.excludesFile`, where ignoring `.claude/` is common and would hide the
    skill bridges from this check.
    """
    cmd = ["git", "ls-files", "-z", "--cached", "--others"]
    if (root / ".gitignore").is_file():
        cmd.append("--exclude-from=.gitignore")
    result = subprocess.run(
        cmd,
        cwd=root,
        check=False,
        capture_output=True,
    )
    if result.returncode != 0:
        detail = result.stderr.decode(errors="backslashreplace").strip()
        raise RuntimeError(detail or "git ls-files failed; run inside a git repository")
    paths: set[Path] = set()
    for item in result.stdout.split(b"\0"):
        if not item:
            continue
        rel = Path(os.fsdecode(item))
        full = root / rel
        if full.exists() or full.is_symlink():
            paths.add(rel)
    return paths


def gitignored_literal_entries(root: Path) -> set[str]:
    """Return literal (non-glob, non-negated) paths declared in `.gitignore`."""
    gitignore = root / ".gitignore"
    if not gitignore.is_file():
        return set()
    entries: set[str] = set()
    for raw_line in split_lines(gitignore.read_text(encoding="utf-8")):
        line = raw_line.strip()
        if not line or line.startswith("#") or line.startswith("!"):
            continue
        if any(ch in line for ch in ("*", "?", "[")):
            continue
        entries.add(line.rstrip("/"))
    return entries


def find_just_bin(root: Path) -> str | None:
    """Locate the pinned `just` binary in `.pixi`, falling back to `PATH`."""
    local_just = root / ".pixi" / "envs" / "default" / "bin" / "just"
    if local_just.is_file() and os.access(local_just, os.X_OK):
        return str(local_just)
    return shutil.which("just")


def load_justfile_dump(root: Path, just_bin: str | None = None) -> dict[str, Any]:
    """Run `just --dump --dump-format json` in `root` and return parsed JSON."""
    binary = just_bin or find_just_bin(root)
    if binary is None:
        raise RuntimeError(
            "just binary not found in .pixi/envs/default/bin or on PATH; "
            "run just initialize or install just"
        )
    result = subprocess.run(
        [binary, "--dump", "--dump-format", "json"],
        cwd=root,
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"just --dump --dump-format json failed: {detail}")
    try:
        parsed = json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"just --dump returned invalid JSON: {exc}") from exc
    if not isinstance(parsed, dict) or not isinstance(parsed.get("recipes"), dict):
        raise RuntimeError("just --dump JSON is missing a top-level 'recipes' object")
    return parsed


def recipe_line_numbers(root: Path) -> dict[str, int]:
    """Map recipe names in `Justfile` to their 1-based line numbers."""
    justfile = root / "Justfile"
    if not justfile.is_file():
        return {}
    mapping: dict[str, int] = {}
    for lineno, line in enumerate(
        split_lines(justfile.read_text(encoding="utf-8")), 1
    ):
        match = JUST_RECIPE_DEF_RE.match(line)
        if match is not None:
            name = match.group(1)
            if name not in {"set", "export", "alias", "import", "mod"}:
                mapping.setdefault(name, lineno)
    return mapping


def check_instruction_files(
    root: Path, paths: set[Path], errors: list[str]
) -> None:
    """Validate `AGENTS.md`, `CLAUDE.md`, and forbid second instruction files."""
    agents_path = root / "AGENTS.md"
    if agents_path.is_symlink() or not agents_path.is_file():
        errors.append(
            "AGENTS.md: missing or not a regular file; "
            f"create AGENTS.md as a regular file with at most {MAX_AGENTS_WORDS} words"
        )
    else:
        word_count = len(agents_path.read_text(encoding="utf-8").split())
        if word_count > MAX_AGENTS_WORDS:
            errors.append(
                f"AGENTS.md: has {word_count} words (maximum is {MAX_AGENTS_WORDS}); "
                "move enforceable rules into checks and cut excess prose"
            )

    claude_path = root / "CLAUDE.md"
    if claude_path.is_symlink() or not claude_path.is_file():
        errors.append(
            "CLAUDE.md: missing or not a regular file; "
            "create CLAUDE.md containing exactly '@AGENTS.md' and a trailing newline"
        )
    elif claude_path.read_text(encoding="utf-8") != EXPECTED_CLAUDE_MD:
        errors.append(
            "CLAUDE.md: must contain exactly '@AGENTS.md\\n'; "
            "put the rule in a check, or in AGENTS.md, and restore CLAUDE.md to '@AGENTS.md'"
        )

    forbidden_hits: set[str] = set()
    for rel in sorted(paths):
        posix = rel.as_posix()
        is_forbidden = (
            posix in FORBIDDEN_INSTRUCTION_FILES
            or any(
                parent in rel.parents for parent in FORBIDDEN_INSTRUCTION_DIRS
            )
            or (
                rel.name in {"AGENTS.md", "CLAUDE.md"}
                and rel.parent != Path(".")
            )
        )
        if is_forbidden:
            forbidden_hits.add(posix)

    # `.gitignore` ignores `.claude/*` for Claude Code runtime state, which
    # would otherwise hide an untracked `.claude/rules/` file from `git ls-files`.
    claude_rules = root / ".claude" / "rules"
    if claude_rules.exists():
        if claude_rules.is_file() or claude_rules.is_symlink():
            forbidden_hits.add(".claude/rules")
        else:
            for item in sorted(claude_rules.rglob("*")):
                if item.is_file() or item.is_symlink():
                    forbidden_hits.add(item.relative_to(root).as_posix())

    for posix in sorted(forbidden_hits):
        errors.append(
            f"{posix}: forbidden second instruction file; "
            "put the rule in a check, or in AGENTS.md, and delete this file"
        )


def looks_like_repo_path(span: str) -> bool:
    """Return True if an inline code span looks like a repository path."""
    if not span or any(ch.isspace() for ch in span):
        return False
    if span.startswith(("-", "@", "#", "$", "<", "http://", "https://")):
        return False
    if "/" in span:
        return True
    if span in KNOWN_ROOT_FILES:
        return True
    suffix = Path(span).suffix
    return suffix in PATH_EXTENSIONS


def check_agents_paths(root: Path, errors: list[str]) -> None:
    """Verify every repository path in an inline code span in `AGENTS.md` exists."""
    agents_path = root / "AGENTS.md"
    if agents_path.is_symlink() or not agents_path.is_file():
        return
    lines = split_lines(agents_path.read_text(encoding="utf-8"))
    ignored_literals = gitignored_literal_entries(root)

    for lineno, in_fence, text in iter_markdown_code(lines):
        if in_fence or not looks_like_repo_path(text):
            continue
        candidate = text
        if candidate.startswith("/") or ".." in Path(candidate).parts:
            errors.append(
                f"AGENTS.md:{lineno}: invalid repository path {candidate!r}; "
                "use a relative path inside the repository"
            )
            continue
        if any(ch in candidate for ch in ("*", "?", "[")):
            if not any(root.glob(candidate)):
                errors.append(
                    f"AGENTS.md:{lineno}: path pattern {candidate!r} matches no files; "
                    "update or remove the reference in AGENTS.md"
                )
            continue
        trimmed = candidate.rstrip("/")
        target = root / trimmed
        if target.exists():
            if candidate.endswith("/") and not target.is_dir():
                errors.append(
                    f"AGENTS.md:{lineno}: path {candidate!r} is not a directory; "
                    "update or remove the reference in AGENTS.md"
                )
            continue
        if trimmed in ignored_literals:
            continue
        errors.append(
            f"AGENTS.md:{lineno}: path {candidate!r} does not exist; "
            "update or remove the reference in AGENTS.md"
        )


def is_recipe_doc_file(rel: Path) -> bool:
    """Return True if `rel` is in scope for checking `just <recipe>` mentions."""
    posix = rel.as_posix()
    if posix in {"AGENTS.md", "README.md", "CONTRIBUTING.md"}:
        return True
    if rel.suffix != ".md":
        return False
    parts = rel.parts
    if len(parts) >= 3 and parts[0] == ".agents" and parts[1] == "skills":
        return True
    if len(parts) >= 2 and parts[0] == "docs":
        if len(parts) >= 3 and parts[1] == "decisions":
            return False
        return True
    if len(parts) == 3 and parts[0] == "crates" and parts[2] == "README.md":
        return True
    return False


def check_just_recipes_in_docs(
    root: Path, paths: set[Path], dump: dict[str, Any], errors: list[str]
) -> None:
    """Check every `just <recipe>` inside code spans and fences in in-scope docs."""
    recipes: dict[str, Any] = dump.get("recipes", {})
    aliases: dict[str, Any] = dump.get("aliases", {})
    public_names = {
        name for name, info in recipes.items() if not info.get("private", False)
    } | set(aliases.keys())
    private_names = {
        name for name, info in recipes.items() if info.get("private", False)
    }

    for rel in sorted(paths):
        if not is_recipe_doc_file(rel):
            continue
        full = root / rel
        if not full.is_file():
            continue
        lines = split_lines(full.read_text(encoding="utf-8"))
        posix = rel.as_posix()
        for lineno, _in_fence, text in iter_markdown_code(lines):
            for match in JUST_RECIPE_RE.finditer(text):
                recipe_name = match.group(1)
                if recipe_name in public_names:
                    continue
                if recipe_name in private_names:
                    errors.append(
                        f"{posix}:{lineno}: 'just {recipe_name}' names a private recipe; "
                        "use a public recipe from `just --list` or update the text"
                    )
                else:
                    errors.append(
                        f"{posix}:{lineno}: unknown recipe 'just {recipe_name}'; "
                        "add the recipe to Justfile or update the command"
                    )


def check_justfile_metadata(
    root: Path, dump: dict[str, Any], errors: list[str]
) -> None:
    """Check every public Justfile recipe has a `[doc('...')]` and one primary group."""
    recipes: dict[str, Any] = dump.get("recipes", {})
    line_map = recipe_line_numbers(root)

    for name in sorted(recipes):
        info = recipes[name]
        if info.get("private", False):
            continue
        loc = f"Justfile:{line_map[name]}" if name in line_map else "Justfile"
        attributes = info.get("attributes", [])

        has_doc_attr = any(
            isinstance(attr, dict) and "doc" in attr for attr in attributes
        )
        doc = info.get("doc")
        if not has_doc_attr or not isinstance(doc, str) or not doc.strip():
            errors.append(
                f"{loc}: public recipe '{name}' is missing a [doc('...')] string; "
                f"add [doc('...')] under {MAX_RECIPE_DOC_LEN} characters"
            )
        elif len(doc) >= MAX_RECIPE_DOC_LEN:
            errors.append(
                f"{loc}: public recipe '{name}' doc string is {len(doc)} characters "
                f"(must be under {MAX_RECIPE_DOC_LEN}); shorten [doc('...')]"
            )

        groups = [
            attr["group"]
            for attr in attributes
            if isinstance(attr, dict) and isinstance(attr.get("group"), str)
        ]
        unknown_groups = [
            g for g in groups if g not in PRIMARY_GROUPS and g != NETWORK_GROUP
        ]
        for group in unknown_groups:
            errors.append(
                f"{loc}: public recipe '{name}' has unknown group '{group}'; "
                "use one of setup, develop, gate, report (plus optional network)"
            )
        primary = [g for g in groups if g in PRIMARY_GROUPS]
        if len(primary) != 1:
            found = ", ".join(primary) if primary else "none"
            errors.append(
                f"{loc}: public recipe '{name}' has {len(primary)} primary group(s) "
                f"({found}); assign exactly one of setup, develop, gate, report "
                "(plus optional network)"
            )


def unquote_scalar(value: str) -> str:
    """Strip one pair of matching single or double quotes from a YAML scalar."""
    if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
        return value[1:-1]
    return value


def parse_frontmatter(path: Path) -> Frontmatter:
    """Parse leading YAML frontmatter (`---` ... `---`) from a Markdown file."""
    lines = split_lines(path.read_text(encoding="utf-8"))
    if not lines or lines[0] != "---":
        raise ValueError("missing opening '---' frontmatter fence")
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx] == "---":
            end_idx = idx
            break
    if end_idx is None:
        raise ValueError("missing closing '---' frontmatter fence")

    fields: dict[str, tuple[int, str]] = {}
    raw_lines = tuple(lines[1:end_idx])
    for offset, line in enumerate(raw_lines, 2):
        if ":" not in line:
            raise ValueError(f"line {offset}: invalid frontmatter line {line!r}")
        key, raw_val = line.split(":", 1)
        key = key.strip()
        if not key:
            raise ValueError(f"line {offset}: empty frontmatter key")
        if key in fields:
            raise ValueError(f"line {offset}: duplicate frontmatter key {key!r}")
        fields[key] = (offset, raw_val.strip())
    return Frontmatter(raw_lines=raw_lines, fields=fields)


def check_skills(root: Path, paths: set[Path], errors: list[str]) -> None:
    """Validate canonical skills under `.agents/skills/` and their bridges."""
    canonical_dirs: dict[str, list[Path]] = {}
    for rel in sorted(paths):
        parts = rel.parts
        if len(parts) >= 2 and parts[0] == ".agents" and parts[1] == "skills":
            if len(parts) == 4 and parts[3] == "SKILL.md":
                canonical_dirs.setdefault(parts[2], []).append(rel)
            else:
                errors.append(
                    f"{rel.as_posix()}: unexpected file under .agents/skills/; "
                    "keep only .agents/skills/<name>/SKILL.md"
                )

    canonical_names = set(canonical_dirs)
    for provider in BRIDGE_PROVIDERS:
        for rel in sorted(paths):
            parts = rel.parts
            if len(parts) >= 2 and parts[0] == f".{provider}" and parts[1] == "skills":
                if len(parts) != 4 or parts[3] != "SKILL.md":
                    errors.append(
                        f"{rel.as_posix()}: unexpected file under .{provider}/skills/; "
                        f"keep only .{provider}/skills/<name>/SKILL.md"
                    )
                elif parts[2] not in canonical_names:
                    errors.append(
                        f"{rel.as_posix()}: orphan bridge without "
                        f".agents/skills/{parts[2]}/SKILL.md; "
                        "delete this bridge or restore the canonical skill"
                    )

    for name in sorted(canonical_names):
        canonical_rel = Path(".agents/skills") / name / "SKILL.md"
        canonical_path = root / canonical_rel
        if canonical_path.is_symlink() or not canonical_path.is_file():
            errors.append(
                f"{canonical_rel.as_posix()}: must be a regular file, not a symlink; "
                "replace with a regular SKILL.md file"
            )
            continue

        try:
            fm = parse_frontmatter(canonical_path)
        except ValueError as exc:
            errors.append(
                f"{canonical_rel.as_posix()}: {exc}; "
                "fix the YAML frontmatter with name and description"
            )
            continue

        if "name" not in fm.fields:
            errors.append(
                f"{canonical_rel.as_posix()}: missing 'name' in frontmatter; "
                f"add 'name: {name}'"
            )
        else:
            name_line, name_raw = fm.fields["name"]
            if unquote_scalar(name_raw) != name:
                errors.append(
                    f"{canonical_rel.as_posix()}:{name_line}: frontmatter name "
                    f"{name_raw!r} does not match directory {name!r}; "
                    f"set 'name: {name}'"
                )

        if "description" not in fm.fields:
            errors.append(
                f"{canonical_rel.as_posix()}: missing 'description' in frontmatter; "
                "add a non-empty description"
            )
        else:
            desc_line, desc_raw = fm.fields["description"]
            if not unquote_scalar(desc_raw).strip():
                errors.append(
                    f"{canonical_rel.as_posix()}:{desc_line}: empty 'description' "
                    "in frontmatter; add a description"
                )

        expected_bridge = (
            "---\n"
            + "\n".join(fm.raw_lines)
            + "\n---\n\n"
            + f"Follow `../../../.agents/skills/{name}/SKILL.md`. "
            + "That file is canonical and this bridge adds nothing to it.\n"
        )

        for provider in BRIDGE_PROVIDERS:
            bridge_rel = Path(f".{provider}/skills") / name / "SKILL.md"
            bridge_path = root / bridge_rel
            if bridge_rel not in paths:
                errors.append(
                    f"{bridge_rel.as_posix()}: missing bridge for skill '{name}'; "
                    f"create {bridge_rel.as_posix()} mirroring {canonical_rel.as_posix()}"
                )
                continue
            if bridge_path.is_symlink() or not bridge_path.is_file():
                errors.append(
                    f"{bridge_rel.as_posix()}: must be a regular file, not a symlink; "
                    "replace with a regular bridge file"
                )
                continue
            actual = bridge_path.read_text(encoding="utf-8")
            if actual != expected_bridge:
                errors.append(
                    f"{bridge_rel.as_posix()}: bridge does not match canonical "
                    f"frontmatter and exact pointer sentence; sync it with "
                    f"{canonical_rel.as_posix()}"
                )


def check_repository(
    root: Path,
    *,
    just_bin: str | None = None,
    just_dump: dict[str, Any] | None = None,
) -> list[str]:
    """Run every check against `root` and return all violations found."""
    errors: list[str] = []
    paths = versioned_paths(root)
    dump = just_dump if just_dump is not None else load_justfile_dump(root, just_bin)

    check_instruction_files(root, paths, errors)
    check_agents_paths(root, errors)
    check_just_recipes_in_docs(root, paths, dump, errors)
    check_justfile_metadata(root, dump, errors)
    check_skills(root, paths, errors)
    return errors


def resolve_root(argv: list[str]) -> Path:
    """Resolve the repository root from CLI arguments or `git rev-parse`."""
    if len(argv) > 1:
        raise RuntimeError("usage: check_agents.py [repo_root]")
    if len(argv) == 1:
        return Path(argv[0]).resolve()
    result = subprocess.run(
        ["git", "rev-parse", "--show-toplevel"],
        check=False,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        detail = result.stderr.strip() or "not inside a git repository"
        raise RuntimeError(detail)
    return Path(result.stdout.strip()).resolve()


def main(argv: list[str]) -> int:
    try:
        root = resolve_root(argv)
        errors = check_repository(root)
    except RuntimeError as exc:
        print(f"check-agents: {exc}", file=sys.stderr)
        return 1

    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        print(
            f"check-agents: {len(errors)} violation(s) found",
            file=sys.stderr,
        )
        return 1

    print("check-agents: all agent, skill, and Justfile checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
