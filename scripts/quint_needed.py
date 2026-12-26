"""Classify whether local repository changes owe `just verify-quint` (decision 0028).

Run through `just quint-needed <mode> <rev> [ci-list] [local-list]` as:
    python -B scripts/quint_needed.py <branch|tree> <rev> [ci-list] [local-list]

Standard library only; reuses helpers from sibling `ci_quint_exempt.py`.
Prints strictly `verify-quint=true` or `verify-quint=false` on stdout, prints
strictly one line-separator-escaped reason line on stderr, and exits 0.
Any error, unknown mode, shallow repo in `branch` mode, overlap across classes,
or unclassified changed path fails closed to `verify-quint=true`.
"""

from __future__ import annotations

import os
from pathlib import Path
import subprocess
import sys
import unicodedata

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ci_quint_exempt as ci  # noqa: E402

DEFAULT_LOCAL_LIST = "scripts/quint-local-paths.txt"
SECTIONS = ("run-local", "defer-to-ci")
RuleSet = tuple[frozenset[str], tuple[tuple[str, ...], ...]]


def sanitize_git_env() -> None:
    """Strip GIT_* overrides once (hooks export GIT_DIR/GIT_INDEX_FILE) and pin read-only Git."""
    for key in [k for k in os.environ if k.startswith("GIT_")]:
        os.environ.pop(key, None)
    os.environ["GIT_OPTIONAL_LOCKS"] = "0"
    os.environ["LC_ALL"] = "C"


def emit(needed: bool, reason: str) -> int:
    sys.stdout.write(f"verify-quint={'true' if needed else 'false'}\n")
    sys.stderr.write(f"quint-needed: {ci.escape_line_separators(reason)}\n")
    return 0


def rules_overlap(first: RuleSet, second: RuleSet) -> str | None:
    """Return a description if two rule sets overlap by whole path components, else None."""
    exact_a, dirs_a = first
    exact_b, dirs_b = second
    if exact_a & exact_b:
        return f"duplicate exact path {sorted(exact_a & exact_b)[0]}"
    for exact, dirs in ((exact_a, dirs_b), (exact_b, dirs_a)):
        for path in sorted(exact):
            if ci.is_exempt(path, frozenset(), dirs):
                return f"path {path} overlaps directory rule"
    for d1 in dirs_a:
        for d2 in dirs_b:
            shared = min(len(d1), len(d2))
            if d1[:shared] == d2[:shared]:
                return f"directories {'/'.join(d1)}/** and {'/'.join(d2)}/** overlap"
    return None


def load_local_lists(path_str: str) -> tuple[RuleSet, RuleSet]:
    """Load and validate `[run-local]` and `[defer-to-ci]` from `path_str`."""
    try:
        raw = Path(path_str).read_bytes()
    except OSError as exc:
        raise ci.FallbackError(f"cannot read local list {path_str}: {exc.strerror or exc}") from exc
    if b"\x00" in raw:
        raise ci.FallbackError(f"local list {path_str} holds a NUL byte")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ci.FallbackError(f"local list {path_str} is not valid UTF-8") from exc
    for ch in text:
        if ch != "\n" and unicodedata.category(ch) in ("Cc", "Zl", "Zp"):
            raise ci.FallbackError(f"local list {path_str} holds forbidden character {ch!r}")

    exact: dict[str, set[str]] = {name: set() for name in SECTIONS}
    dirs: dict[str, list[tuple[str, ...]]] = {name: [] for name in SECTIONS}
    seen: set[str] = set()
    section: str | None = None

    for lineno, line in enumerate(text.split("\n"), 1):
        if not line.strip() or line.startswith("#"):
            continue
        if line != line.strip():
            raise ci.FallbackError(f"local list line {lineno} has leading or trailing whitespace")
        if line.startswith("[") and line.endswith("]"):
            name = line[1:-1]
            if name not in SECTIONS or name in seen:
                raise ci.FallbackError(f"local list line {lineno} has invalid section [{name}]")
            seen.add(name)
            section = name
            continue
        if section is None:
            raise ci.FallbackError(f"local list line {lineno} precedes any section")
        if line.startswith("/") or line.endswith("/"):
            raise ci.FallbackError(f"local list line {lineno} has leading or trailing slash")
        parts = line.split("/")
        if parts[-1] == "**":
            if len(parts) == 1:
                raise ci.FallbackError(f"local list line {lineno} is bare '**'")
            for comp in parts[:-1]:
                ci.validate_component(comp, lineno)
            dirs[section].append(tuple(parts[:-1]))
        else:
            for comp in parts:
                ci.validate_component(comp, lineno)
            exact[section].add(line)

    for name in SECTIONS:
        if name not in seen or (not exact[name] and not dirs[name]):
            raise ci.FallbackError(f"local list {path_str} missing or empty [{name}]")
    return (
        (frozenset(exact["run-local"]), tuple(dirs["run-local"])),
        (frozenset(exact["defer-to-ci"]), tuple(dirs["defer-to-ci"])),
    )


def run_git_bytes(args: list[str], label: str) -> bytes:
    try:
        proc = subprocess.run(["git", *args], env=ci.git_env(), capture_output=True, check=False)
    except OSError as exc:
        raise ci.FallbackError(f"cannot run {label}: {exc}") from exc
    if proc.returncode != 0:
        raise ci.FallbackError(f"{label} failed (exit {proc.returncode})")
    return proc.stdout


def parse_nul_paths(raw: bytes, label: str) -> list[str]:
    if not raw:
        return []
    if not raw.endswith(b"\x00"):
        raise ci.FallbackError(f"{label} output did not end with NUL")
    paths: list[str] = []
    for chunk in raw[:-1].split(b"\x00"):
        if not chunk:
            raise ci.FallbackError(f"{label} output held an empty path")
        try:
            paths.append(chunk.decode("utf-8"))
        except UnicodeDecodeError as exc:
            raise ci.FallbackError(f"{label} output held a non-UTF-8 path") from exc
    return paths


def resolve_refs(mode: str, rev: str) -> tuple[str, str]:
    raw_top = run_git_bytes(["rev-parse", "--show-toplevel"], "git rev-parse --show-toplevel")
    try:
        top = raw_top.decode("utf-8").rstrip("\r\n")
    except UnicodeDecodeError as exc:
        raise ci.FallbackError("repository root path is not valid UTF-8") from exc
    if not top or os.path.realpath(top) != os.path.realpath(os.getcwd()):
        raise ci.FallbackError("must run from repository root")
    if mode == "branch":
        if run_git_bytes(["rev-parse", "--is-shallow-repository"], "git rev-parse").strip() != b"false":
            raise ci.FallbackError("shallow repository")
        base_sha = ci.resolve_commit(rev, "base")
        head_sha = ci.resolve_commit("HEAD", "head")
        raw = run_git_bytes(["merge-base", "--all", base_sha, head_sha], "git merge-base")
        bases = [line for line in raw.decode("ascii", "strict").splitlines() if line]
        if len(bases) != 1:
            raise ci.FallbackError(f"expected 1 merge base, got {len(bases)}")
        return bases[0], head_sha
    if mode == "tree":
        ref_sha = ci.resolve_commit(rev, "commit")
        head_sha = ci.resolve_commit("HEAD", "head")
        return ref_sha, head_sha
    raise ci.FallbackError(f"unknown mode {mode or '<empty>'} (expected 'branch' or 'tree')")


def changed_paths(ref_sha: str, head_sha: str) -> list[str]:
    diff = [
        "-c", "diff.renames=false", "-c", "diff.autorefreshindex=false",
        "diff", "-z", "--no-renames", "--ignore-submodules=none", "--name-only",
    ]
    found: set[str] = set()
    for args, label in (
        ([*diff, ref_sha, head_sha], "git diff HEAD"),
        ([*diff, "--cached", ref_sha], "git diff --cached"),
        ([*diff, ref_sha], "git diff"),
        (["ls-files", "-z", "--others", "--exclude-standard"], "git ls-files"),
    ):
        found.update(parse_nul_paths(run_git_bytes(args, label), label))
    return sorted(found)


def classify(argv: list[str]) -> int:
    if len(argv) not in (2, 3, 4):
        return emit(True, "fallback: expected <branch|tree> <rev> [ci-list] [local-list]")
    mode, rev = argv[0], argv[1]
    ci_list = argv[2] if len(argv) >= 3 else ci.DEFAULT_LIST
    local_list = argv[3] if len(argv) == 4 else DEFAULT_LOCAL_LIST

    try:
        ci_rules = ci.load_exempt_list(ci_list)
        run_local, defer_to_ci = load_local_lists(local_list)
        for a, b in ((ci_rules, defer_to_ci), (ci_rules, run_local), (defer_to_ci, run_local)):
            overlap = rules_overlap(a, b)
            if overlap is not None:
                raise ci.FallbackError(f"overlapping path lists: {overlap}")
        paths = changed_paths(*resolve_refs(mode, rev))
    except ci.FallbackError as exc:
        return emit(True, f"fallback: {exc}")

    if not paths:
        return emit(False, "no changed paths")
    ci_count = 0
    defer_count = 0
    for path in paths:
        if ci.is_exempt(path, *ci_rules):
            ci_count += 1
        elif ci.is_exempt(path, *defer_to_ci):
            defer_count += 1
        elif ci.is_exempt(path, *run_local):
            return emit(True, f"model input {path}")
        else:
            return emit(True, f"unclassified {path}")
    return emit(False, f"all {len(paths)} paths skipped ({ci_count} ci-exempt, {defer_count} deferred to CI)")


def main() -> int:
    try:
        sanitize_git_env()
        return classify(sys.argv[1:])
    except Exception as exc:  # fail closed on any unexpected error
        return emit(True, f"fallback: unexpected {type(exc).__name__}: {exc}")


if __name__ == "__main__":
    sys.exit(main())
