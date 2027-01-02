"""Verify Allium specification waivers and config references in every `SPEC_GROUPS` set.

Checks:
- At least one `.allium` specification file exists in each folder, and every
  file can be read and modelled with `allium model`.
- Every line mentioning `allium-ignore` is a well-formed whole-line directive
  (`-- allium-ignore code[, code]`) preceded by a comment explaining the reason.
- Every waived code is active: blanking one directive at a time in a temporary copy
  of the specification directory and its co-checked `gate_set` directories (with
  their relative layout preserved) causes `alliumpy.check` or `alliumpy.analyse`
  to report every code on that directive on the next line.
- Every `config.name` and `alias/config.name` outside comments and string literals
  names a declared `use` alias and a config field reported by `allium model`.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

import alliumpy

WAIVER_RE = re.compile(
    r"^\s*--\s+allium-ignore\s+"
    r"([A-Za-z][A-Za-z0-9_.-]*(?:\s*,\s*[A-Za-z][A-Za-z0-9_.-]*)*)\s*$"
)
PRAGMA_RE = re.compile(r"^allium\s*:")
USE_RE = re.compile(r'^\s*use\s+"([^"]+)"\s+as\s+([A-Za-z_][A-Za-z0-9_]*)\s*$')
CONFIG_REF_RE = re.compile(
    r"(?<![A-Za-z0-9_./])(?:(?P<alias>[A-Za-z_][A-Za-z0-9_]*)/)?"
    r"config\.(?P<field>[A-Za-z_][A-Za-z0-9_]*)"
)


def find_allium(allium_bin: str | None = None) -> str | None:
    """Locate the `allium` command beside the active Python interpreter or on PATH."""
    if allium_bin:
        return allium_bin
    sibling = Path(sys.executable).parent / "allium"
    if sibling.is_file() and os.access(sibling, os.X_OK):
        return str(sibling)
    return shutil.which("allium")


def strip_line(line: str) -> tuple[str, str]:
    """Return `(no_comments, code_only)` for one Allium source line."""
    no_comments: list[str] = []
    code_only: list[str] = []
    i, n = 0, len(line)
    while i < n:
        ch = line[i]
        if ch == "-" and i + 1 < n and line[i + 1] == "-":
            break
        if ch == '"':
            no_comments.append(ch)
            code_only.append(" ")
            i += 1
            while i < n:
                c = line[i]
                no_comments.append(c)
                code_only.append(" ")
                i += 1
                if c == "\\" and i < n:
                    no_comments.append(line[i])
                    code_only.append(" ")
                    i += 1
                elif c == '"':
                    break
        elif ch == "`":
            no_comments.append(ch)
            code_only.append(" ")
            i += 1
            while i < n:
                c = line[i]
                no_comments.append(c)
                code_only.append(" ")
                i += 1
                if c == "`":
                    break
        else:
            no_comments.append(ch)
            code_only.append(ch)
            i += 1
    return "".join(no_comments), "".join(code_only)


def has_reason_comment(lines: list[str], idx: int) -> bool:
    """Return True when the line before `idx` is a comment giving a reason."""
    if idx == 0:
        return False
    prev = lines[idx - 1].strip()
    if not prev.startswith("--"):
        return False
    reason = prev[2:].strip()
    return (
        bool(reason)
        and any(c.isalnum() for c in reason)
        and "allium-ignore" not in reason
        and PRAGMA_RE.match(reason) is None
    )


def load_model_config(
    path: Path,
    binary: str,
    cache: dict[Path, tuple[set[str] | None, str | None]],
) -> tuple[set[str] | None, str | None]:
    """Return `(config_names, error)` for `path` using `allium model`."""
    key = path.resolve()
    if key in cache:
        return cache[key]
    if not path.is_file():
        result = (None, f"file does not exist: {path}")
        cache[key] = result
        return result
    try:
        res = subprocess.run(
            [binary, "model", str(path)],
            check=False,
            capture_output=True,
            text=True,
        )
    except OSError as exc:
        result = (None, f"failed to run allium model: {exc}")
        cache[key] = result
        return result
    data: object = None
    if res.stdout.strip():
        try:
            data = json.loads(res.stdout)
        except json.JSONDecodeError as exc:
            result = (None, f"allium model returned invalid JSON: {exc}")
            cache[key] = result
            return result
    if res.returncode != 0 or not isinstance(data, dict):
        detail = res.stderr.strip()
        if isinstance(data, dict) and data.get("diagnostics"):
            first = data["diagnostics"][0]
            if isinstance(first, dict) and first.get("message"):
                detail = str(first["message"])
        result = (None, detail or f"allium model exited {res.returncode}")
        cache[key] = result
        return result
    if data.get("diagnostics"):
        first = data["diagnostics"][0]
        detail = str(first.get("message", first)) if isinstance(first, dict) else str(first)
        result = (None, f"allium model reported diagnostics: {detail}")
        cache[key] = result
        return result
    raw_config = data.get("config", [])
    if not isinstance(raw_config, list):
        result = (None, "allium model returned non-list config field")
        cache[key] = result
        return result
    names: set[str] = set()
    for item in raw_config:
        if not isinstance(item, dict) or not isinstance(item.get("name"), str):
            result = (None, "allium model returned malformed config entry")
            cache[key] = result
            return result
        names.add(item["name"])
    result = (names, None)
    cache[key] = result
    return result


def display_path(path: Path, specs_dir: Path, display_root: Path | None) -> str:
    """Format `path` relative to `display_root` when possible, else `specs_dir`."""
    if display_root is not None:
        try:
            return path.relative_to(display_root).as_posix()
        except ValueError:
            pass
    try:
        return path.relative_to(specs_dir).as_posix()
    except ValueError:
        return path.as_posix()


def check_waivers(
    specs_dir: Path,
    sources: dict[Path, str],
    display_root: Path | None,
    errors: list[str],
    *,
    gate_set: Sequence[Path] | None = None,
) -> None:
    """Verify waiver syntax, reason comments, and that no waived code is stale.

    When provided, `gate_set` lists the co-checked directories and includes `specs_dir`.
    """
    waivers: list[tuple[Path, int, list[str]]] = []
    for path, text in sources.items():
        rel = display_path(path, specs_dir, display_root)
        lines = text.splitlines()
        for idx, line in enumerate(lines):
            if "allium-ignore" not in line:
                continue
            lineno = idx + 1
            match = WAIVER_RE.match(line)
            if match is None:
                errors.append(
                    f"{rel}:{lineno}: malformed allium-ignore directive; "
                    "use a whole line '-- allium-ignore code[, code]'"
                )
                continue
            if not has_reason_comment(lines, idx):
                errors.append(
                    f"{rel}:{lineno}: waiver must be preceded by a comment explaining the reason"
                )
            codes = [code.strip() for code in match.group(1).split(",")]
            seen: set[str] = set()
            unique_codes: list[str] = []
            for code in codes:
                if code in seen:
                    errors.append(f"{rel}:{lineno}: duplicate code '{code}' in waiver")
                else:
                    seen.add(code)
                    unique_codes.append(code)
            waivers.append((path, lineno, unique_codes))

    if not waivers:
        return

    folders = gate_set or (specs_dir,)
    common = Path(os.path.commonpath([f.resolve() for f in folders]))

    with tempfile.TemporaryDirectory(prefix="check-specs-") as td:
        tmp_root = Path(td) / "specs"
        copies = {f: tmp_root / f.resolve().relative_to(common) for f in folders}
        for folder, dest in copies.items():
            try:
                shutil.copytree(folder, dest)
            except (shutil.Error, OSError) as exc:
                errors.append(
                    f"{display_path(folder, specs_dir, display_root)}:1: "
                    f"cannot copy specs directory to verify waivers: {exc}"
                )
                return

        tmp_specs = copies[specs_dir]
        check_paths = [str(dest) for dest in copies.values()]

        for path, lineno, codes in waivers:
            rel = display_path(path, specs_dir, display_root)
            tmp_file = tmp_specs / path.relative_to(specs_dir)
            original = sources[path]
            mutated_lines = original.splitlines()
            mutated_lines[lineno - 1] = "--"
            suffix = "\n" if original.endswith("\n") else ""
            tmp_file.write_text("\n".join(mutated_lines) + suffix, encoding="utf-8")
            try:
                check_rep = alliumpy.check(check_paths)
                analyse_rep = alliumpy.analyse(check_paths)
            except alliumpy.AlliumError as exc:
                errors.append(f"{rel}:{lineno}: checker failed while verifying waiver: {exc}")
                continue
            finally:
                tmp_file.write_text(original, encoding="utf-8")

            target = tmp_file.resolve()
            reported: set[str] = set()
            found_file = False
            for report in (check_rep, analyse_rep):
                for file_report in report.files:
                    if Path(file_report.spec_file).resolve() != target:
                        continue
                    found_file = True
                    for diag in file_report.diagnostics:
                        if diag.line == lineno + 1 and diag.code:
                            reported.add(diag.code)
            if not found_file:
                errors.append(f"{rel}:{lineno}: checker returned no report while verifying waiver")
                continue
            for code in codes:
                if code not in reported:
                    errors.append(
                        f"{rel}:{lineno}: stale waiver for '{code}' "
                        f"(not reported on line {lineno + 1})"
                    )


def check_config_references(
    specs_dir: Path,
    sources: dict[Path, str],
    binary: str,
    display_root: Path | None,
    errors: list[str],
) -> None:
    """Verify every `config.name` and `alias/config.name` against `allium model`."""
    model_cache: dict[Path, tuple[set[str] | None, str | None]] = {}
    for path, text in sources.items():
        rel = display_path(path, specs_dir, display_root)
        own_config, model_err = load_model_config(path, binary, model_cache)
        if model_err is not None or own_config is None:
            errors.append(f"{rel}:1: cannot model specification: {model_err}")
            continue

        uses: dict[str, str] = {}
        code_lines: list[tuple[int, str]] = []
        for lineno, line in enumerate(text.splitlines(), 1):
            no_comments, code_only = strip_line(line)
            if match := USE_RE.match(no_comments):
                uses[match.group(2)] = match.group(1)
            code_lines.append((lineno, code_only))

        for lineno, code_only in code_lines:
            for match in CONFIG_REF_RE.finditer(code_only):
                alias = match.group("alias")
                field = match.group("field")
                if alias is None:
                    if field not in own_config:
                        errors.append(
                            f"{rel}:{lineno}: unknown config field 'config.{field}'"
                        )
                    continue
                if alias not in uses:
                    errors.append(
                        f"{rel}:{lineno}: undeclared alias '{alias}' "
                        f"in '{alias}/config.{field}'"
                    )
                    continue
                target_spec = uses[alias]
                target_path = path.parent / target_spec
                target_config, target_err = load_model_config(
                    target_path, binary, model_cache
                )
                if target_err is not None or target_config is None:
                    errors.append(
                        f"{rel}:{lineno}: cannot model '{target_spec}' "
                        f"for '{alias}/config.{field}': {target_err}"
                    )
                elif field not in target_config:
                    errors.append(
                        f"{rel}:{lineno}: unknown config field '{alias}/config.{field}'"
                    )


def check_specs(
    specs_dir: Path,
    *,
    display_root: Path | None = None,
    allium_bin: str | None = None,
    gate_set: Sequence[Path] | None = None,
) -> list[str]:
    """Run all specification checks over `.allium` files under `specs_dir`.

    When provided, `gate_set` lists the co-checked directories and includes `specs_dir`.
    """
    errors: list[str] = []
    specs_label = display_path(specs_dir, specs_dir, display_root)
    if not specs_dir.is_dir():
        return [f"{specs_label}:1: specification directory does not exist"]

    files = sorted(p for p in specs_dir.rglob("*.allium") if not p.is_dir())
    if not files:
        return [f"{specs_label}:1: no .allium specification files found"]

    binary = find_allium(allium_bin)
    if binary is None:
        return [f"{specs_label}:1: allium command not found; run just initialize"]

    sources: dict[Path, str] = {}
    for path in files:
        rel = display_path(path, specs_dir, display_root)
        try:
            sources[path] = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{rel}:1: cannot read specification: {exc}")

    if sources:
        check_waivers(specs_dir, sources, display_root, errors, gate_set=gate_set)
        check_config_references(specs_dir, sources, binary, display_root, errors)
    return errors


# Must match the `alliumpy gate` calls in the Justfile's `check-specs` recipe, as
# tests/scripts/test_check_specs.py verifies.
SPEC_GROUPS: tuple[tuple[Path, ...], ...] = (
    (
        Path("docs") / "specs",
        Path("crates") / "pocket" / "specs",
        Path("crates") / "record-queue" / "specs",
    ),
    (
        Path("crates") / "record-queue" / "specs",
        Path("crates") / "record-queue-py" / "specs",
    ),
    (
        Path("crates") / "record-queue" / "specs",
        Path("crates") / "pocket" / "specs",
        Path("crates") / "libpachinko-py" / "specs",
    ),
)


def main() -> int:
    root = Path.cwd()
    errors: list[str] = []
    for group in SPEC_GROUPS:
        gate_set = tuple(root / rel for rel in group)
        for specs_dir in gate_set:
            errors.extend(check_specs(specs_dir, display_root=root, gate_set=gate_set))
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        return 1
    print("check-specs: all waivers and config references verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
