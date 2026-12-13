"""Classify whether a Git diff must run CI's Quint verification jobs (decision 0028).

Run through `just ci-changes <event> <base> <head> [list]` as:
    python -B scripts/ci_quint_exempt.py <event> <base> <head> [list]

Standard library only. Prints strictly one line on stdout (`quint=true` or
`quint=false`), prints strictly one reason line on stderr:
  - `ci-changes: not exempt <path>`
  - `ci-changes: all <N> paths exempt`
  - `ci-changes: fallback: <why>`
and exits 0.

Returns `quint=false` only when:
  1. `<event>` is literally `pull_request`,
  2. `<list>` is readable, non-empty and holds only valid exact paths or
    `dir/**` rules (plus blank lines and `#` comments),
  3. `<base>` and `<head>` both resolve as commits,
  4. `git diff -z --no-renames --ignore-submodules=none --name-only <base> <head>`
    succeeds and lists at least one path (an empty diff is a fallback to `quint=true`),
    and
  5. every changed path matches the exempt list by exact path or whole leading
    path components.

Any uncertainty or error falls back to `quint=true`.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unicodedata

DEFAULT_LIST = "scripts/quint-exempt-paths.txt"
FORBIDDEN_CHARS = frozenset("*?[]\\\t\r\n\x00")
LINE_SEPARATORS = frozenset("\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029\x00")


class FallbackError(Exception):
    """Any condition that forces `quint=true` with a fallback reason."""


def escape_line_separators(text: str) -> str:
    return "".join(repr(ch)[1:-1] if ch in LINE_SEPARATORS else ch for ch in text)


def emit(quint: bool, reason: str) -> int:
    verdict = "true" if quint else "false"
    sys.stdout.write(f"quint={verdict}\n")
    sys.stderr.write(f"ci-changes: {escape_line_separators(reason)}\n")
    return 0


def validate_component(component: str, lineno: int) -> None:
    if not component or component in (".", ".."):
        raise FallbackError(f"exempt list line {lineno} has invalid path component")
    if any(ch in FORBIDDEN_CHARS or ord(ch) < 0x20 for ch in component):
        raise FallbackError(f"exempt list line {lineno} has forbidden character")


def load_exempt_list(path_str: str) -> tuple[frozenset[str], tuple[tuple[str, ...], ...]]:
    path = Path(path_str)
    try:
        raw = path.read_bytes()
    except OSError as exc:
        raise FallbackError(f"cannot read exempt list {path_str}: {exc.strerror or exc}") from exc
    if b"\x00" in raw:
        raise FallbackError(f"exempt list {path_str} holds a NUL byte")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise FallbackError(f"exempt list {path_str} is not valid UTF-8") from exc

    for ch in text:
        if ch != "\n" and unicodedata.category(ch) in ("Cc", "Zl", "Zp"):
            raise FallbackError(
                f"exempt list {path_str} holds forbidden control or line separator {ch!r}"
            )

    exact: set[str] = set()
    dir_prefixes: list[tuple[str, ...]] = []

    for lineno, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if line != line.strip():
            raise FallbackError(f"exempt list line {lineno} has leading or trailing whitespace")
        if line.startswith("/") or line.endswith("/"):
            raise FallbackError(f"exempt list line {lineno} has leading or trailing slash")
        parts = line.split("/")
        if parts[-1] == "**":
            dir_parts = parts[:-1]
            if not dir_parts:
                raise FallbackError(f"exempt list line {lineno} is bare '**'")
            for comp in dir_parts:
                validate_component(comp, lineno)
            dir_prefixes.append(tuple(dir_parts))
        else:
            for comp in parts:
                validate_component(comp, lineno)
            exact.add(line)

    if not exact and not dir_prefixes:
        raise FallbackError(f"exempt list {path_str} is empty")
    return frozenset(exact), tuple(dir_prefixes)


def git_env() -> dict[str, str]:
    env = os.environ.copy()
    env["LC_ALL"] = "C"
    return env


def resolve_commit(rev: str, label: str) -> str:
    if not rev or rev.startswith("-"):
        raise FallbackError(f"{label} revision {rev!r} is invalid")
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"{rev}^{{commit}}"],
            env=git_env(),
            capture_output=True,
            text=True,
            check=False,
        )
    except OSError as exc:
        raise FallbackError(f"cannot run git: {exc}") from exc
    sha = proc.stdout.strip()
    if proc.returncode != 0 or not sha or "\n" in sha:
        raise FallbackError(f"{label} commit {rev} does not resolve")
    return sha


def diff_paths(base_sha: str, head_sha: str) -> list[str]:
    try:
        proc = subprocess.run(
            [
                "git",
                "-c",
                "diff.renames=false",
                "diff",
                "-z",
                "--no-renames",
                "--ignore-submodules=none",
                "--name-only",
                base_sha,
                head_sha,
            ],
            env=git_env(),
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise FallbackError(f"cannot run git diff: {exc}") from exc
    if proc.returncode != 0:
        raise FallbackError(f"git diff failed (exit {proc.returncode})")
    raw = proc.stdout
    if not raw:
        raise FallbackError("diff is empty (0 changed paths)")
    if not raw.endswith(b"\x00"):
        raise FallbackError("git diff -z output did not end with NUL")
    chunks = raw[:-1].split(b"\x00")
    paths: list[str] = []
    for chunk in chunks:
        if not chunk:
            raise FallbackError("git diff -z output held an empty path")
        try:
            paths.append(chunk.decode("utf-8"))
        except UnicodeDecodeError as exc:
            raise FallbackError("git diff -z output held a non-UTF-8 path") from exc
    return paths


def is_exempt(
    path: str,
    exact: frozenset[str],
    dir_prefixes: tuple[tuple[str, ...], ...],
) -> bool:
    if path in exact:
        return True
    parts = tuple(path.split("/"))
    for prefix in dir_prefixes:
        if len(parts) > len(prefix) and parts[: len(prefix)] == prefix:
            return True
    return False


def classify(argv: list[str]) -> int:
    if len(argv) not in (3, 4):
        return emit(True, "fallback: expected <event> <base> <head> [list]")
    event, base_rev, head_rev = argv[0], argv[1], argv[2]
    list_path = argv[3] if len(argv) == 4 else DEFAULT_LIST

    if event != "pull_request":
        return emit(True, f"fallback: event is {event or '<empty>'}, not pull_request")

    try:
        exact, dir_prefixes = load_exempt_list(list_path)
        base_sha = resolve_commit(base_rev, "base")
        head_sha = resolve_commit(head_rev, "head")
        paths = diff_paths(base_sha, head_sha)
    except FallbackError as exc:
        return emit(True, f"fallback: {exc}")

    for path in paths:
        if not is_exempt(path, exact, dir_prefixes):
            return emit(True, f"not exempt {path}")

    return emit(False, f"all {len(paths)} paths exempt")


def main() -> int:
    try:
        return classify(sys.argv[1:])
    except Exception as exc:  # fail closed on any unexpected error
        return emit(True, f"fallback: unexpected {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
