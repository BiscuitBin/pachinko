"""Lint sh and bash fences in tickets with shellcheck.

Run as the `shell-fences` prek hook under the shellcheck-py repository, whose
environment puts the pinned `shellcheck` binary on PATH. Standard library only.

Scope (T37, decision B): `tickets/CONVENTIONS.md`, `tickets/README.md`, and
every ticket whose frontmatter `status:` is not `done`. Every fence in an
in-scope file must carry a recognised tag: `sh` is linted with `-s sh`, `bash`
with `-s bash`, both with `-o check-extra-masked-returns`. Untagged fences,
unknown tags, and unclosed fences fail closed.
"""

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

SHELL_TAGS = frozenset({"sh", "bash"})
NON_SHELL_TAGS = frozenset({
    "allium",
    "diff",
    "http",
    "json",
    "just",
    "markdown",
    "md",
    "python",
    "quint",
    "rust",
    "text",
    "toml",
    "yaml",
    "yml",
})
ALWAYS_IN_SCOPE_NAMES = frozenset({"CONVENTIONS.md", "README.md"})

OPEN_FENCE_RE = re.compile(
    r"^(?P<prefix>(?:[ \t]*>)*[ \t]*(?:(?:[-+*]|\d+[.)])[ \t]+)?)"
    r"(?P<marker>`{3,}|~{3,})(?P<info>.*)$"
)
STATUS_RE = re.compile(r"^status[ \t]*:(.*)$")


@dataclass(frozen=True)
class Fence:
    path: str
    start_line: int
    dialect: str
    body: str


def split_lines(text: str) -> list[str]:
    """Split text on LF (stripping optional CR), preserving 1-to-1 line numbers."""
    if not text:
        return []
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    return [line[:-1] if line.endswith("\r") else line for line in lines]


def is_done_ticket(path: Path, lines: list[str]) -> bool:
    """Return True only for a ticket with valid frontmatter whose status is done.

    Fails closed (returns False, keeping the file in scope) on CONVENTIONS.md,
    README.md, missing or unclosed frontmatter, missing or duplicate status
    keys, or any status other than exact `done`.
    """
    if path.name in ALWAYS_IN_SCOPE_NAMES:
        return False
    if not lines or lines[0] != "---":
        return False
    end_idx = None
    for i in range(1, len(lines)):
        if lines[i] == "---":
            end_idx = i
            break
    if end_idx is None:
        return False
    statuses = []
    for line in lines[1:end_idx]:
        match = STATUS_RE.match(line)
        if match is not None:
            statuses.append(match.group(1).strip())
    if len(statuses) != 1:
        return False
    raw = statuses[0]
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        raw = raw[1:-1]
    return raw == "done"


def strip_blockquote_prefix(line: str, depth: int) -> str:
    """Strip `depth` leading Markdown blockquote markers from `line`."""
    rest = line
    for _ in range(depth):
        match = re.match(r"^[ \t]*>[ ]?", rest)
        if match is None:
            break
        rest = rest[match.end() :]
    return rest


def dedent_fence_line(line: str, quote_depth: int, indent_len: int) -> str:
    """Remove blockquote prefix and up to `indent_len` leading spaces."""
    rest = strip_blockquote_prefix(line, quote_depth) if quote_depth else line
    if not rest.strip():
        return ""
    stripped = 0
    while stripped < indent_len and stripped < len(rest) and rest[stripped] in (" ", "\t"):
        stripped += 1
    return rest[stripped:]


def extract_fences(raw_path: str, lines: list[str]) -> tuple[list[Fence], list[str]]:
    """Extract shell fences from Markdown lines, failing closed on parse defects."""
    fences: list[Fence] = []
    errors: list[str] = []

    in_fence = False
    marker_char = ""
    marker_len = 0
    quote_depth = 0
    indent_len = 0
    info = ""
    start_line = 0
    body_lines: list[str] = []

    for line_no, line in enumerate(lines, start=1):
        if not in_fence:
            match = OPEN_FENCE_RE.match(line)
            if match is None:
                continue
            marker = match.group("marker")
            info_raw = match.group("info")
            if marker[0] == "`" and "`" in info_raw:
                continue
            prefix = match.group("prefix")
            quote_depth = prefix.count(">")
            tail_ws = prefix.rsplit(">", 1)[-1] if quote_depth else prefix
            if quote_depth and tail_ws.startswith(" "):
                tail_ws = tail_ws[1:]
            indent_len = len(tail_ws)
            marker_char = marker[0]
            marker_len = len(marker)
            info = info_raw.strip()
            start_line = line_no
            body_lines = []
            in_fence = True
            continue

        rest = strip_blockquote_prefix(line, quote_depth) if quote_depth else line
        close_re = re.compile(rf"^[ \t]*{re.escape(marker_char)}{{{marker_len},}}[ \t]*$")
        if close_re.match(rest) is not None:
            in_fence = False
            if info in SHELL_TAGS:
                dedented = [
                    dedent_fence_line(body_line, quote_depth, indent_len)
                    for body_line in body_lines
                ]
                body = "\n".join(dedented) + ("\n" if dedented else "")
                fences.append(
                    Fence(
                        path=raw_path,
                        start_line=start_line,
                        dialect=info,
                        body=body,
                    )
                )
            elif info not in NON_SHELL_TAGS:
                if not info:
                    errors.append(
                        f"{raw_path}:{start_line}: untagged code fence "
                        "(expected 'sh', 'bash', or a known non-shell tag)"
                    )
                else:
                    errors.append(
                        f"{raw_path}:{start_line}: unknown code fence tag {info!r} "
                        "(expected 'sh', 'bash', or a known non-shell tag)"
                    )
        else:
            body_lines.append(line)

    if in_fence:
        errors.append(
            f"{raw_path}:{start_line}: unclosed code fence "
            f"({marker_char * marker_len}{info})"
        )

    return fences, errors


def lint_fence(
    fence: Fence, shellcheck_bin: str, tmp_dir: Path, index: int
) -> list[str]:
    """Run shellcheck on one extracted fence and map findings to Markdown lines."""
    script_path = tmp_dir / f"fence_{index}.sh"
    script_path.write_text(fence.body, encoding="utf-8")

    proc = subprocess.run(
        [
            shellcheck_bin,
            "-s",
            fence.dialect,
            "-o",
            "check-extra-masked-returns",
            "-f",
            "gcc",
            str(script_path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode == 0:
        return []

    findings: list[str] = []
    gcc_re = re.compile(rf"^{re.escape(str(script_path))}:(\d+):(\d+): (.*)$")
    for out_line in split_lines(proc.stdout):
        if not out_line:
            continue
        match = gcc_re.match(out_line)
        if match is not None:
            md_line = fence.start_line + int(match.group(1))
            col = match.group(2)
            msg = match.group(3)
            findings.append(
                f"{fence.path}:{md_line}:{col}: {msg} "
                f"(fence at line {fence.start_line}, dialect {fence.dialect})"
            )
        else:
            findings.append(f"{fence.path}:{fence.start_line}: {out_line}")

    for err_line in split_lines(proc.stderr):
        if err_line:
            findings.append(
                f"{fence.path}:{fence.start_line}: shellcheck stderr: {err_line}"
            )

    if not findings:
        findings.append(
            f"{fence.path}:{fence.start_line}: shellcheck exited {proc.returncode} "
            f"with no output (dialect {fence.dialect})"
        )
    return findings


def main(argv: list[str]) -> int:
    if not argv:
        print("shell-fences: no input files given", file=sys.stderr)
        return 1

    shellcheck_bin = shutil.which("shellcheck")
    if shellcheck_bin is None:
        print("shell-fences: shellcheck not found on PATH", file=sys.stderr)
        return 1

    checked_fences = 0
    in_scope_files = 0
    skipped_done = 0
    errors: list[str] = []
    no_fence_files: list[str] = []

    with tempfile.TemporaryDirectory(prefix="shell-fences-") as tmp_name:
        tmp_dir = Path(tmp_name)
        for raw_path in argv:
            path = Path(raw_path)
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"{raw_path}: cannot read file: {exc}")
                continue

            lines = split_lines(text)
            if is_done_ticket(path, lines):
                skipped_done += 1
                continue

            in_scope_files += 1
            fences, parse_errors = extract_fences(raw_path, lines)
            errors.extend(parse_errors)
            if not fences and not parse_errors:
                no_fence_files.append(raw_path)

            for fence in fences:
                checked_fences += 1
                errors.extend(
                    lint_fence(fence, shellcheck_bin, tmp_dir, checked_fences)
                )

    for raw_path in no_fence_files:
        print(f"shell-fences: {raw_path}: 0 shell fences (nothing checked)")

    fence_word = "fence" if checked_fences == 1 else "fences"
    file_word = "file" if in_scope_files == 1 else "files"
    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        print(
            f"shell-fences: {len(errors)} finding(s) in {checked_fences} {fence_word} "
            f"across {in_scope_files} in-scope {file_word} ({skipped_done} done skipped)",
            file=sys.stderr,
        )
        return 1

    print(
        f"shell-fences: checked {checked_fences} {fence_word} "
        f"across {in_scope_files} in-scope {file_word} ({skipped_done} done skipped)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
