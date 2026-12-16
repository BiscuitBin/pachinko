"""Lint sh and bash fences in tickets with shellcheck.

Run as the `shell-fences` prek hook under the shellcheck-py repository, whose
environment puts the pinned `shellcheck` binary on PATH. Standard library only.

Scope (T37, decision B): `tickets/CONVENTIONS.md`, `tickets/README.md`, and
every ticket whose frontmatter `status:` is not `done`. Every fence in an
in-scope file must carry a recognised language as the first word of its info
string: `sh` is linted with `-s sh`, `bash` with `-s bash`, both with
`-o check-extra-masked-returns`. Untagged fences, unknown languages, fences
behind unsupported or indented blockquote container prefixes, and unclosed
top-level fences fail closed. Fences inside an unindented blockquote or list
item close implicitly when the container ends (per CommonMark), and the
terminating line is reprocessed.

Decision 0028 (amended 2026-12-15): any non-comment line inside an in-scope `sh`
or `bash` fence that runs the exact recipe `just verify-quint` (not `-part`, not
`-join`, not inside a quoted argument) must match the canonical one-line
`just quint-needed` conditional.
"""

from __future__ import annotations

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
# Temporary exemption for in-flight tickets handed back by T68;
# remove each entry once that ticket updates or marks `status: done`.
VERIFY_QUINT_EXEMPT_TICKETS = frozenset({
    "T60-record-names-and-put-route.md",
})

# Exact `just verify-quint` recipe call (not `-part` or `-join`).
EXACT_VERIFY_QUINT_RE = re.compile(
    r"(?<![A-Za-z0-9_./-])just[ \t]+verify-quint(?![A-Za-z0-9_-])"
)
# Canonical one-line conditional (decision 0028, Stop 1 Q5): prints the real
# exit status of `just verify-quint` when run and fails closed on any error.
CANONICAL_VERIFY_QUINT_RE = re.compile(
    r'^if v=\$\(just quint-needed (?:branch|tree) '
    r'(?:[^\s;&|()\'"`]+|"[^\s`"()]+")\) '
    r'&& \[ "\$v" = "verify-quint=false" \]; '
    r'then echo (?:"[^"\n`$;|&]+"|\'[^\'\n]+\'); '
    r'else just verify-quint; fi'
    r'(?:; (?:echo "[^"\n`$;|&]*\$\?[^"\n`$;|&]*"'
    r'|rc=\$\?; echo "[^"\n`$;|&]*(?:\$rc|\$\{rc\})[^"\n`$;|&]*"))?$'
)

# Fence opener at column 0 of an already-stripped line.
FENCE_START_RE = re.compile(r"^(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
# Plain or space-indented fence (including continuation lines inside a list item).
PLAIN_OPEN_RE = re.compile(r"^(?P<ws>[ ]*)(?P<marker>`{3,}|~{3,})(?P<info>.*)$")
# Single list item marker on the opening line.
LIST_OPEN_RE = re.compile(
    r"^(?P<ws>[ ]*)(?P<list>(?:[-+*]|\d+[.)])[ ]+)(?P<extra_ws>[ ]*)"
    r"(?P<marker>`{3,}|~{3,})(?P<info>.*)$"
)
# List item opener for tracking active list-item content indentation.
LIST_ITEM_RE = re.compile(r"^(?P<ws>[ ]*)(?P<marker>[-+*]|\d+[.)])(?P<after>[ ]+|$)")
# Strict frontmatter line patterns (R2): bare identifier key at column 0 or
# two-space list continuation.
FM_KEY_VAL_RE = re.compile(
    r"^(?P<key>[A-Za-z_][A-Za-z0-9_]*):(?:[ \t]+(?P<val>.*)|[ \t]*)$"
)
FM_LIST_CONT_RE = re.compile(r"^  - .+$")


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
    """Return True only for a ticket with strict frontmatter whose status is done.

    Exempts a ticket only when every line inside its YAML frontmatter is blank,
    a plain `key: value` with a bare identifier key `[A-Za-z_][A-Za-z0-9_]*` at
    column 0 (no flow mappings or multi-line scalars), or a `  - item`
    continuation, and exactly one key is `status` with value literally `done`.
    Anything else stays in scope.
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

    status_values: list[str] = []
    saw_key = False
    for line in lines[1:end_idx]:
        if line.strip() == "":
            continue
        match = FM_KEY_VAL_RE.match(line)
        if match is not None:
            saw_key = True
            key = match.group("key")
            val = (match.group("val") or "").strip()
            # Reject flow mappings, block/multi-line scalar indicators, and
            # unclosed single-line quotes (multi-line quoted scalars).
            if val.startswith(("{", "|", ">")):
                return False
            if val.startswith(('"', "'")) and (len(val) < 2 or val[-1] != val[0]):
                return False
            if key == "status":
                status_values.append(val)
            continue
        if saw_key and FM_LIST_CONT_RE.match(line) is not None:
            item_val = line[4:].strip()
            if item_val.startswith(("{", "|", ">")):
                return False
            continue
        return False

    return len(status_values) == 1 and status_values[0] == "done"


def parse_quote_prefix(
    line: str, max_depth: int | None = None
) -> tuple[int, str, str]:
    """Consume leading `>` blockquote markers in linear time.

    Returns `(depth, first_ws, rest)` where `first_ws` is the spaces (0 to 3)
    before the first `>` (empty if `depth == 0`) and `rest` is the text after
    the consumed `>` markers (and at most one optional space after each `>`).
    """
    n = len(line)
    pos = 0
    depth = 0
    first_ws = ""
    while max_depth is None or depth < max_depth:
        ws_start = pos
        while pos < n and line[pos] == " " and (pos - ws_start) < 3:
            pos += 1
        if pos < n and line[pos] == ">":
            if depth == 0:
                first_ws = line[ws_start:pos]
            pos += 1
            if pos < n and line[pos] == " ":
                pos += 1
            depth += 1
        else:
            pos = ws_start
            break
    return depth, first_ws, line[pos:]


def strip_blockquote_prefix_strict(
    line: str, depth: int, expected_first_ws: str
) -> str | None:
    """Strip exactly `depth` leading blockquote markers with matching `first_ws`."""
    got_depth, first_ws, rest = parse_quote_prefix(line, max_depth=depth)
    if got_depth != depth or first_ws != expected_first_ws:
        return None
    return rest


def is_inline_code_span(marker: str, info_raw: str) -> bool:
    """Per CommonMark, a backtick fence info string cannot contain backticks."""
    return marker[0] == "`" and "`" in info_raw


def has_unsupported_container_fence(line: str) -> bool:
    """Return True if `line` opens a fence behind an unsupported container prefix.

    Runs in linear time with no nested-quantifier regexes. Call only after the
    supported plain, unindented-blockquote, and single-list-item openers have
    been checked.
    """
    n = len(line)
    pos = 0
    saw_container_or_tab = False
    while pos < n:
        if line[pos] == " ":
            pos += 1
            continue
        if line[pos] == "\t":
            saw_container_or_tab = True
            pos += 1
            continue
        if line[pos] == ">":
            saw_container_or_tab = True
            pos += 1
            continue
        if (
            line[pos] in ("-", "+", "*")
            and pos + 1 < n
            and line[pos + 1] in (" ", "\t")
        ):
            saw_container_or_tab = True
            pos += 2
            continue
        if line[pos].isdigit():
            end = pos
            while end < n and line[end].isdigit():
                end += 1
            if (
                end < n
                and line[end] in (".", ")")
                and end + 1 < n
                and line[end + 1] in (" ", "\t")
            ):
                saw_container_or_tab = True
                pos = end + 2
                continue
        break
    if not saw_container_or_tab:
        return False
    match = FENCE_START_RE.match(line[pos:])
    if match is None:
        return False
    return not is_inline_code_span(match.group("marker"), match.group("info"))


def dedent_fence_line(
    line: str, quote_depth: int, quote_first_ws: str, indent_len: int
) -> str:
    """Remove blockquote prefix and up to `indent_len` leading spaces."""
    if quote_depth:
        stripped_quote = strip_blockquote_prefix_strict(
            line, quote_depth, quote_first_ws
        )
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
    quote_first_ws: str,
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
            dedent_fence_line(body_line, quote_depth, quote_first_ws, indent_len)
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


def extract_fences(raw_path: str, lines: list[str]) -> tuple[list[Fence], list[str]]:
    """Extract shell fences from Markdown lines, failing closed on parse defects."""
    fences: list[Fence] = []
    errors: list[str] = []

    in_fence = False
    marker_char = ""
    marker_len = 0
    quote_depth = 0
    quote_first_ws = ""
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
                rest = strip_blockquote_prefix_strict(line, quote_depth, quote_first_ws)
                if rest is None:
                    finish_fence(
                        raw_path,
                        start_line,
                        info,
                        body_lines,
                        quote_depth,
                        quote_first_ws,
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
                        quote_first_ws,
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
                    quote_first_ws,
                    indent_len,
                    fences,
                    errors,
                )
                in_fence = False
            else:
                body_lines.append(line)
            idx += 1
            continue

        # Not inside a fence: parse leading blockquote markers linearly and
        # update active list-item stack.
        cur_q_depth, cur_q_first_ws, after_quotes = parse_quote_prefix(line)
        while list_stack and list_stack[-1][0] > cur_q_depth:
            list_stack.pop()
        if cur_q_depth == 0 and after_quotes.strip():
            col = leading_columns(after_quotes)
            while (
                list_stack
                and list_stack[-1][0] == 0
                and col < list_stack[-1][1]
            ):
                list_stack.pop()
        elif cur_q_depth > 0 and cur_q_first_ws == "" and after_quotes.strip():
            col = leading_columns(after_quotes)
            while (
                list_stack
                and list_stack[-1][0] == cur_q_depth
                and col < list_stack[-1][1]
            ):
                list_stack.pop()

        # 1. Blockquote fence opener.
        if cur_q_depth > 0:
            match_q_fence = PLAIN_OPEN_RE.match(after_quotes)
            if match_q_fence is not None and not is_inline_code_span(
                match_q_fence.group("marker"), match_q_fence.group("info")
            ):
                # R1: fail closed on a fence in a blockquote with leading
                # indentation before its first `>` (e.g. a quote nested in a list).
                if cur_q_first_ws != "":
                    errors.append(
                        f"{raw_path}:{line_no}: unsupported indented blockquote "
                        "prefix before code fence"
                    )
                    idx += 1
                    continue
                marker = match_q_fence.group("marker")
                quote_depth = cur_q_depth
                quote_first_ws = cur_q_first_ws
                container_list_indent = (
                    list_stack[-1][1]
                    if list_stack and list_stack[-1][0] == quote_depth
                    else None
                )
                indent_len = len(match_q_fence.group("ws"))
                marker_char = marker[0]
                marker_len = len(marker)
                info = match_q_fence.group("info").strip()
                start_line = line_no
                body_lines = []
                in_fence = True
                idx += 1
                continue

        # 2. Single list-item fence opener (top-level only; list inside quote
        # falls through to unsupported-container fail-closed below).
        if cur_q_depth == 0:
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
                quote_first_ws = ""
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

            # 3. Plain or space-indented fence opener.
            match_plain = PLAIN_OPEN_RE.match(line)
            if match_plain is not None and not is_inline_code_span(
                match_plain.group("marker"), match_plain.group("info")
            ):
                marker = match_plain.group("marker")
                ws_len = len(match_plain.group("ws"))
                quote_depth = 0
                quote_first_ws = ""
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
        # (such as `- > ```sh`, `> - ```sh`, `    > ```sh`, or tab-indented).
        if has_unsupported_container_fence(line):
            errors.append(
                f"{raw_path}:{line_no}: unsupported container prefix before code fence"
            )
            idx += 1
            continue

        # Track non-fence list items so indented continuation fences know their
        # enclosing list-item content column (top-level or unindented quotes).
        if cur_q_depth == 0 or cur_q_first_ws == "":
            match_item = LIST_ITEM_RE.match(after_quotes)
            if match_item is not None:
                ws_len = len(match_item.group("ws"))
                marker_text = match_item.group("marker")
                after = match_item.group("after")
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
                quote_first_ws,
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


def unquoted_code(line: str) -> str:
    """Return `line` with quoted payloads cleared and trailing `#` comments dropped."""
    out: list[str] = []
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            if not in_single and not in_double:
                out.append(" ")
            escaped = False
            continue
        if in_single:
            if ch == "'":
                in_single = False
            continue
        if in_double:
            if ch == "\\":
                escaped = True
            elif ch == '"':
                in_double = False
            continue
        if ch == "\\":
            escaped = True
            continue
        if ch == "'":
            in_single = True
            continue
        if ch == '"':
            in_double = True
            continue
        if ch == "#" and (idx == 0 or line[idx - 1] in " \t;|&()"):
            break
        out.append(ch)
    return "".join(out)


def check_verify_quint(fence: Fence, path: Path) -> list[str]:
    """Require any non-comment `just verify-quint` call to use the canonical one-line form."""
    if path.name in VERIFY_QUINT_EXEMPT_TICKETS:
        return []
    findings: list[str] = []
    for offset, raw_line in enumerate(split_lines(fence.body), 1):
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if EXACT_VERIFY_QUINT_RE.search(unquoted_code(stripped)) is None:
            continue
        if CANONICAL_VERIFY_QUINT_RE.match(stripped) is None:
            md_line = fence.start_line + offset
            findings.append(
                f"{fence.path}:{md_line}: `just verify-quint` must use the canonical "
                'one-line conditional: if v=$(just quint-needed branch|tree REV) && '
                '[ "$v" = "verify-quint=false" ]; then echo ...; else just verify-quint; fi '
                f"(fence at line {fence.start_line}, dialect {fence.dialect})"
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
                errors.extend(check_verify_quint(fence, path))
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
