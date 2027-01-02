"""Verify the Allium specifications beyond what `alliumpy gate` reports.

Checks on every `SPEC_GROUPS` set:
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

Checks on `pachinko.allium` and on the layer map, read with `allium parse`: the table in
docs/how-to/work-with-the-specs.md lists each one, and what it does not see.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import Any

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

BOARD = Path("docs") / "specs" / "pachinko.allium"
POCKET = Path("crates") / "pocket" / "specs" / "pocket.allium"
RECORD_QUEUE = Path("crates") / "record-queue" / "specs" / "record-queue.allium"
LAYER_MAP = Path("docs") / "reference" / "spec-layer-map.md"
ACCESS = ("MemberAccess", "OptionalAccess")  # `a.b` and `a?.b`
# `NoEffects` or `PocketWork.pull`, in code style.
CONSTRUCT_RE = re.compile(r"`([A-Z][\w.]*)`")
# `pocket.allium`: `CreatePocket`, `NoEffects`; the file counts up to the semicolon.
CITATION_RE = re.compile(r"`([\w-]+\.allium)`((?::| `)[^;|]*)")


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


def parse_spec(path: Path, binary: str) -> dict[str, Any]:
    """Return the syntax tree of `path` from `allium parse`, or raise for a bad file."""
    res = subprocess.run([binary, "parse", str(path)], check=True, capture_output=True, text=True)
    data = json.loads(res.stdout)
    if data["diagnostics"]:
        raise ValueError(f"{path}: {data['diagnostics'][0]}")
    return data["module"]


def nodes(tree: object, *kinds: str) -> Iterator[dict[str, Any]]:
    """Yield every node of these kinds anywhere in `tree`, such as each `Call`."""
    for key, value in tree.items() if isinstance(tree, dict) else enumerate(tree):
        if key in kinds and isinstance(value, dict):
            yield value
        if isinstance(value, dict | list):
            yield from nodes(value, *kinds)


def dotted(access: dict[str, Any] | None) -> tuple[str | None, str | None]:
    """Return `("a", "b")` for `a.b`, with None for `a` when it is not a plain name."""
    if access is None:
        return None, None
    return access["object"].get("Ident", {}).get("name"), access["field"]["name"]


def blocks(module: dict[str, Any], kind: str) -> dict[str, dict[str, Any]]:
    """Return each top-level `kind` block by name, as what follows each `name:` inside it."""
    found = (decl["Block"] for decl in module["declarations"] if "Block" in decl)
    return {
        block["name"]["name"]: {
            field["name"]["name"]: field["value"]
            for item in block["items"]
            if (field := item["kind"].get("Assignment"))
        }
        for block in found
        if block["kind"] == kind
    }


def declared(module: dict[str, Any]) -> dict[str | None, set[str]]:
    """Return each construct that `module` declares or emits, with the names inside it."""
    found: dict[str | None, set[str]] = {}
    for decl in module["declarations"]:
        construct = decl.get("Block") or decl.get("Invariant") or {}
        if construct.get("name"):
            inner = [kind for item in construct.get("items", []) for kind in item["kind"].values()]
            found[construct["name"]["name"]] = {k["name"]["name"] for k in inner if k.get("name")}
    emitted = {call["function"].get("Ident", {}).get("name") for call in nodes(module, "Call")}
    # A guarantee, or an invariant inside an entity, is cited without its owner.
    return {name: set() for name in emitted.union(*found.values())} | found


def check_board_rule(
    rule: dict[str, Any], operations: dict[str, Any], values: dict[str, dict[str, Any]]
) -> Iterator[tuple[int, str]]:
    """Yield `(offset, message)` for each fault in how a rule uses an answer or the counter."""
    types: dict[str, str | None] = {}  # of each `let`: its value type, if it has one

    def value_type(expr: dict[str, Any]) -> str | None:
        owner, name = dotted(expr.get("Call", {}).get("function", {}).get("MemberAccess"))
        if owner == "PocketWork":
            return operations.get(name, {}).get("field", {}).get("name")
        access = expr.get("MemberAccess") or expr.get("OptionalAccess")
        if access is None:
            return types.get(expr.get("Ident", {}).get("name"))
        field = values.get(value_type(access["object"]), {}).get(access["field"]["name"], {})
        return field.get("TypeOptional", {}).get("inner", field).get("Ident", {}).get("name")

    for let in nodes(rule, "Let", "LetExpr"):
        types[let["name"]["name"]] = value_type(let["value"])
    for access in nodes(rule, *ACCESS):
        answer, name = value_type(access["object"]), access["field"]["name"]
        if answer in values and name not in values[answer]:
            yield access["span"]["start"], f"{answer} has no field '{name}'"

    for clause in nodes(rule, "Clause"):
        target = clause["value"].get("Comparison", {}).get("left", {}).get("MemberAccess")
        if clause["keyword"] != "ensures" or dotted(target)[1] == "next_position":
            continue
        for access in nodes(clause, *ACCESS):
            if dotted(access)[1] == "next_position":
                yield access["span"]["start"], "next_position is new here; use a let above ensures"


def check_board_module(module: dict[str, Any]) -> Iterator[tuple[int, str]]:
    """Yield `(offset, message)` for each fault in the board's specification."""
    for decl in module["declarations"]:
        for kind in {"Use", "Deferred"} & decl.keys():
            yield decl[kind]["span"]["start"], f"the board has no '{kind.lower()}' line"

    contracts = blocks(module, "Contract")
    for clause in nodes(module, "ContractsClause"):
        for entry in clause["entries"]:
            if entry["qualifier"] or entry["name"]["name"] not in contracts:
                yield entry["span"]["start"], f"no contract '{entry['name']['name']}' in this file"

    enums = {name: declared(module)[name] for name in blocks(module, "Enum")}
    for access in nodes(module, *ACCESS):
        owner, name = dotted(access)
        if owner in enums and name not in enums[owner]:
            yield access["span"]["start"], f"{owner} has no value '{name}'"

    signatures = contracts.get("PocketWork", {})
    operations = {n: s["ProjectionMap"] for n, s in signatures.items() if "ProjectionMap" in s}
    if not signatures or signatures.keys() != operations.keys():
        yield 0, "contract PocketWork needs operations, each with a value type as its answer"
    rules = [d for d in module["declarations"] if d.get("Block", {}).get("kind") == "Rule"]
    allowed = []
    for let in nodes(rules, "Let"):
        call = let["value"].get("Call", {"function": {}})
        function = call["function"].get("MemberAccess")
        owner, name = dotted(function)
        if owner == "PocketWork" and name in operations:
            allowed.append(function["object"]["Ident"])
            arguments = operations[name]["source"]  # one argument has no Block around it
            count = len(arguments["Block"]["items"]) if "Block" in arguments else 1
            if len(call["args"]) != count:
                yield call["span"]["start"], f"PocketWork.{name} takes {count} arguments"
    for ident in nodes(module, "Ident"):
        if ident["name"] == "PocketWork" and not any(ident is known for known in allowed):
            message = "write `let answer = PocketWork.operation(...)`, with a declared operation"
            yield ident["span"]["start"], message

    for rule in rules:
        yield from check_board_rule(rule, operations, blocks(module, "Value"))


def check_layer_map(page: str, specs: dict[str, dict[str, Any]]) -> Iterator[tuple[int, str]]:
    """Yield `(line, message)` for each name that the layer map lacks or gets wrong."""
    names = {file: declared(module) for file, module in specs.items()}
    contracts = blocks(specs[BOARD.name], "Contract")
    needed = {f"{owner}.{name}" for owner in contracts for name in names[BOARD.name][owner]}
    for clause in nodes(specs[POCKET.name], "ContractsClause"):
        needed |= {e["name"]["name"] for e in clause["entries"] if e["direction"] == "Demands"}

    def known(name: str, file: str) -> bool:
        owner, _, inner = name.partition(".")
        found = names.get(file, {})
        return owner in found and (not inner or inner in found[owner])

    for lineno, line in enumerate(page.splitlines(), 1):
        if line.startswith("|"):
            for name in CONSTRUCT_RE.findall(line.split("|")[1]):
                needed -= {name, name.partition(".")[0]}
        for file, cited in CITATION_RE.findall(line):
            if not cited.startswith(": `"):
                yield lineno, f"write a citation as `{file}`: `Name`"
            for name in CONSTRUCT_RE.findall(cited):
                if not known(name, file):
                    yield lineno, f"{file} does not declare {name}"
        for name in CONSTRUCT_RE.findall(line):
            if not any(known(name, file) for file in names):
                yield lineno, f"no specification declares {name}"
    for name in sorted(needed):
        yield 1, f"no row has {name} in its first cell"


def check_board(root: Path, allium_bin: str | None = None) -> list[str]:
    """Check that the board's specification stands alone and that the layer map fits it."""
    binary = find_allium(allium_bin) or "allium"
    try:
        paths = (BOARD, POCKET, RECORD_QUEUE)
        specs = {path.name: parse_spec(root / path, binary) for path in paths}
        source = (root / BOARD).read_bytes()
        page = (root / LAYER_MAP).read_text(encoding="utf-8")
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        return [f"{BOARD.as_posix()}:1: cannot check the board and the layer map: {exc}"]
    return [
        f"{BOARD.as_posix()}:{source.count(b'\n', 0, offset) + 1}: {message}"
        for offset, message in check_board_module(specs[BOARD.name])
    ] + [
        f"{LAYER_MAP.as_posix()}:{lineno}: {message}"
        for lineno, message in check_layer_map(page, specs)
    ]


# Must match the `alliumpy gate` calls in the Justfile's `check-specs` recipe, as
# tests/scripts/test_check_specs.py verifies. docs/specs stands alone: that shows
# that the board's specification needs no other.
SPEC_GROUPS: tuple[tuple[Path, ...], ...] = (
    (Path("docs") / "specs",),
    (
        Path("crates") / "record-queue" / "specs",
        Path("crates") / "record-queue-py" / "specs",
    ),
    (
        Path("docs") / "specs",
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
    errors.extend(check_board(root))
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        return 1
    print("check-specs: waivers, config references, the board and the layer map verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
