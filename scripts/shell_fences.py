"""Lint sh and bash fences in tickets with shellcheck.

Run as the `shell-fences` prek hook under the shellcheck-py repository, whose
environment puts the pinned `shellcheck` binary on PATH. Standard library only.

Scope (T37, decision B): `tickets/CONVENTIONS.md`, `tickets/README.md`, and
every ticket whose frontmatter `status:` is not `done`. Every fence in an
in-scope file must carry a recognised language as the first word of its info
string: `sh` is linted with `-s sh`, `bash` with `-s bash`, both with
`-o check-extra-masked-returns`. Untagged fences, unknown languages, fences
behind unsupported container prefixes, and unclosed top-level fences fail
closed. Fences inside a blockquote or list item close implicitly when the
container ends (per CommonMark), and the terminating line is reprocessed.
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

# Supported openers:
# 1. Plain or space-indented fence (including continuation lines inside a list item).
PLAIN_OPEN_RE = re.compile(r"^(?P<ws>[ ]*)(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
# 2. Blockquote container (one or more `>` markers, no list marker).
QUOTE_OPEN_RE = re.compile(
    r"^(?P<quotes>(?:[ ]{0,3}>[ ]?)+)(?P<ws>[ ]*)(?P<marker>`{3,}|~{3,})(?P<info>.*)$"
)
# 3. Single list item marker on the opening line.
LIST_OPEN_RE = re.compile(
    r"^(?P<ws>[ ]*)(?P<list>(?:[-+*]|\d+[.)])[ ]+)(?P<extra_ws>[ ]*)"
    r"(?P<marker>`{3,}|~{3,})(?P<info>.*)$"
)
# Any fence marker behind a container prefix (or tab indent) not supported above:
# fail closed so nested containers such as `- > ```sh` or `> - ```sh` cannot slip past.
UNSUPPORTED_OPEN_RE = re.compile(
    r"^(?:[ \t]*(?:>|(?:[-+*]|\d+[.)])[ \t]+)(?:[ \t]*|[ \t]*(?:>|(?:[-+*]|\d+[.)])[ \t]+))*"
    r"|[ \t]*\t[ \t]*)(?P<marker>`{3,}|~{3,})(?P<info>.*)$"
)
# List item opener for tracking active list-item content indentation.
LIST_ITEM_RE = re.compile(r"^(?P<ws>[ ]*)(?P<marker>[-+*]|\d+[.)])(?P<after>[ ]+|$)")
# Match any spelling of a `status` key in YAML frontmatter (bare or quoted,
# top-level or indented) so duplicates or indented keys fail closed.
ANY_STATUS_KEY_RE = re.compile(r"^[ \t]*(?:status|\"status\"|'status')[ \t]*:(.*)$")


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


def leading_columns(line: str) -> int:
    """Return column width of leading spaces/tabs (tab stops every 4 columns)."""
    col = 0
    for ch in line:
        if ch == " ":
            col += 1
        elif ch == "\t":
            col += 4 - (col % 4)
        else:
            break
    return col


def is_done_ticket(path: Path, lines: list[str]) -> bool:
    """Return True only for a ticket with valid frontmatter whose status is done.

    Counts every spelling of the `status` key in frontmatter (bare, single- or
    double-quoted, with or without leading whitespace). Returns True only when
    there is exactly one such key, it is at top level (no leading whitespace),
    and its value is literally `done` (bare or matching-quoted). Everything else
    stays in scope.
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
    matches = []
    for line in lines[1:end_idx]:
        match = ANY_STATUS_KEY_RE.match(line)
        if match is not None:
            matches.append((line, match.group(1).strip()))
    if len(matches) != 1:
        return False
    matched_line, raw = matches[0]
    if matched_line[0] in (" ", "\t"):
        return False
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in ("'", '"'):
        raw = raw[1:-1]
    return raw == "done"


def strip_blockquote_prefix_strict(line: str, depth: int) -> str | None:
    """Strip exactly `depth` leading Markdown blockquote markers, or return None."""
    rest = line
    for _ in range(depth):
        match = re.match(r"^[ ]{0,3}>[ ]?", rest)
        if match is None:
            return None
        rest = rest[match.end() :]
    return rest


def split_leading_quotes(line: str) -> tuple[int, str]:
    """Strip all leading blockquote markers (0-3 spaces + `>` + optional space)."""
    depth = 0
    rest = line
    while True:
        match = re.match(r"^[ ]{0,3}>[ ]?", rest)
        if match is None:
            break
        depth += 1
        rest = rest[match.end() :]
    return depth, rest


def dedent_fence_line(line: str, quote_depth: int, indent_len: int) -> str:
    """Remove blockquote prefix and up to `indent_len` leading spaces."""
    if quote_depth:
        stripped_quote = strip_blockquote_prefix_strict(line, quote_depth)
        rest = "" if stripped_quote is None else stripped_quote
    else:
        rest = line
    if not rest.strip():
        return ""
    stripped = 0
    while stripped < indent_len and stripped < len(rest) and rest[stripped] == " ":
        stripped += 1
    return rest[stripped:]


def finish_fence(
    raw_path: str,
    start_line: int,
    info: str,
    body_lines: list[str],
    quote_depth: int,
    indent_len: int,
    fences: list[Fence],
    errors: list[str],
) -> None:
    """Validate a completed fence's language tag and record shell fences."""
    if not info:
        errors.append(
            f"{raw_path}:{start_line}: untagged code fence "
            "(expected 'sh', 'bash', or a known non-shell language)"
        )
        return
    lang = info.split()[0]
    if lang in SHELL_TAGS:
        dedented = [
            dedent_fence_line(body_line, quote_depth, indent_len)
            for body_line in body_lines
        ]
        body = "\n".join(dedented) + ("\n" if dedented else "")
        fences.append(
            Fence(
                path=raw_path,
                start_line=start_line,
                dialect=lang,
                body=body,
            )
        )
    elif lang not in NON_SHELL_TAGS:
        errors.append(
            f"{raw_path}:{start_line}: unknown code fence language {lang!r} "
            "(expected 'sh', 'bash', or a known non-shell language)"
        )


def is_inline_code_span(marker: str, info_raw: str) -> bool:
    """Per CommonMark, a backtick fence info string cannot contain backticks."""
    return marker[0] == "`" and "`" in info_raw


def extract_fences(raw_path: str, lines: list[str]) -> tuple[list[Fence], list[str]]:
    """Extract shell fences from Markdown lines, failing closed on parse defects."""
    fences: list[Fence] = []
    errors: list[str] = []

    in_fence = False
    marker_char = ""
    marker_len = 0
    quote_depth = 0
    container_list_indent: int | None = None
    indent_len = 0
    info = ""
    start_line = 0
    body_lines: list[str] = []

    # Stack of active (quote_depth, list_content_indent) pairs outside fences.
    list_stack: list[tuple[int, int]] = []

    idx = 0
    while idx < len(lines):
        line = lines[idx]
        line_no = idx + 1

        if in_fence:
            # Check container termination before checking for a closing fence:
            # per CommonMark, a fence inside a blockquote or list item closes
            # implicitly when its container ends, and that line is reprocessed.
            if quote_depth > 0:
                rest = strip_blockquote_prefix_strict(line, quote_depth)
                if rest is None:
                    finish_fence(
                        raw_path,
                        start_line,
                        info,
                        body_lines,
                        quote_depth,
                        indent_len,
                        fences,
                        errors,
                    )
                    in_fence = False
                    # Reprocess `line` as a possible opener outside the blockquote.
                    continue
            else:
                rest = line

            if container_list_indent is not None and rest.strip():
                if leading_columns(rest) < container_list_indent:
                    finish_fence(
                        raw_path,
                        start_line,
                        info,
                        body_lines,
                        quote_depth,
                        indent_len,
                        fences,
                        errors,
                    )
                    in_fence = False
                    # Reprocess `line` outside the ended list item.
                    continue

            max_close_indent = max(container_list_indent or 0, indent_len) + 3
            close_re = re.compile(
                rf"^[ ]{{0,{max_close_indent}}}{re.escape(marker_char)}{{{marker_len},}}[ \t]*$"
            )
            if close_re.match(rest) is not None:
                finish_fence(
                    raw_path,
                    start_line,
                    info,
                    body_lines,
                    quote_depth,
                    indent_len,
                    fences,
                    errors,
                )
                in_fence = False
            else:
                body_lines.append(line)
            idx += 1
            continue

        # Not inside a fence: update active list-item stack for current line.
        cur_q_depth, after_quotes = split_leading_quotes(line)
        while list_stack and list_stack[-1][0] > cur_q_depth:
            list_stack.pop()
        if after_quotes.strip():
            col = leading_columns(after_quotes)
            while (
                list_stack
                and list_stack[-1][0] == cur_q_depth
                and col < list_stack[-1][1]
            ):
                list_stack.pop()

        # Check supported openers first.
        match_quote = QUOTE_OPEN_RE.match(line)
        if match_quote is not None and not is_inline_code_span(
            match_quote.group("marker"), match_quote.group("info")
        ):
            marker = match_quote.group("marker")
            quote_depth = match_quote.group("quotes").count(">")
            container_list_indent = (
                list_stack[-1][1]
                if list_stack and list_stack[-1][0] == quote_depth
                else None
            )
            indent_len = len(match_quote.group("ws"))
            marker_char = marker[0]
            marker_len = len(marker)
            info = match_quote.group("info").strip()
            start_line = line_no
            body_lines = []
            in_fence = True
            idx += 1
            continue

        match_list = LIST_OPEN_RE.match(line)
        if match_list is not None and not is_inline_code_span(
            match_list.group("marker"), match_list.group("info")
        ):
            marker = match_list.group("marker")
            ws_len = len(match_list.group("ws"))
            list_len = len(match_list.group("list"))
            extra_len = len(match_list.group("extra_ws"))
            item_indent = ws_len + list_len
            list_stack.append((0, item_indent))
            quote_depth = 0
            container_list_indent = item_indent
            indent_len = item_indent + extra_len
            marker_char = marker[0]
            marker_len = len(marker)
            info = match_list.group("info").strip()
            start_line = line_no
            body_lines = []
            in_fence = True
            idx += 1
            continue

        match_plain = PLAIN_OPEN_RE.match(line)
        if match_plain is not None and not is_inline_code_span(
            match_plain.group("marker"), match_plain.group("info")
        ):
            marker = match_plain.group("marker")
            ws_len = len(match_plain.group("ws"))
            quote_depth = 0
            container_list_indent = (
                list_stack[-1][1]
                if list_stack and list_stack[-1][0] == 0
                else None
            )
            indent_len = ws_len
            marker_char = marker[0]
            marker_len = len(marker)
            info = match_plain.group("info").strip()
            start_line = line_no
            body_lines = []
            in_fence = True
            idx += 1
            continue

        # Fail closed on fence markers behind unsupported container prefixes
        # (such as `- > ```sh`, `> - ```sh`, or tab-indented fences).
        match_unsupported = UNSUPPORTED_OPEN_RE.match(line)
        if match_unsupported is not None and not is_inline_code_span(
            match_unsupported.group("marker"), match_unsupported.group("info")
        ):
            errors.append(
                f"{raw_path}:{line_no}: unsupported container prefix before code fence"
            )
            idx += 1
            continue

        # Track non-fence list items so indented continuation fences know their
        # enclosing list-item content column (both top-level and inside quotes).
        match_item = LIST_ITEM_RE.match(after_quotes)
        if match_item is not None:
            ws_len = len(match_item.group("ws"))
            marker_text = match_item.group("marker")
            after = match_item.group("after")
            # Per CommonMark §5.2, 1 to 4 spaces set the content column; empty
            # or 5+ spaces default to marker width + 1.
            after_len = len(after) if 1 <= len(after) <= 4 else 1
            list_stack.append((cur_q_depth, ws_len + len(marker_text) + after_len))

        idx += 1

    if in_fence:
        if quote_depth > 0 or container_list_indent is not None:
            # A fence inside a container that reaches EOF closes implicitly with
            # the container, and is still checked (never dropped).
            finish_fence(
                raw_path,
                start_line,
                info,
                body_lines,
                quote_depth,
                indent_len,
                fences,
                errors,
            )
        else:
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
