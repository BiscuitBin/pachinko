"""Enforce Cargo manifest dependency policy (decision 0007 and crate direction).

Checks `[workspace.dependencies]` in `Cargo.toml` and every dependency table in
`crates/*/Cargo.toml`:
- Third-party dependencies write a full `x.y.z` requirement with no operator.
- Third-party dependencies carry a `# ...` comment directly above (path and
  `workspace = true` entries are exempt from repeating the note).
- `crates/libpachinko/Cargo.toml` never names `pachinko` in any dependency
  table, including dev-dependencies and build-dependencies.
"""

from __future__ import annotations

from pathlib import Path
import re, sys, tomllib
from typing import Any

XYZ_RE = re.compile(r"^\d+\.\d+\.\d+$")
DEP_TABLES = ("dependencies", "dev-dependencies", "build-dependencies")
SECTION_RE = re.compile(r"^\s*\[([^\[].*)\]\s*(?:#.*)?$")
KEY_RE = re.compile(r"""^\s*["']?([A-Za-z0-9_-]+)["']?\s*[.=]""")


def unquote(text: str) -> str:
    return re.sub(r"[\"'\s]", "", text)


def find_dep_lines(lines: list[str]) -> dict[tuple[str, str], int]:
    """Map `(table, dependency)`, both without quotes or spaces, to a line number."""
    section = ""
    found: dict[tuple[str, str], int] = {}
    for lineno, line in enumerate(lines, 1):
        if m_sec := SECTION_RE.match(line):
            section = unquote(m_sec.group(1))
            parent, _, name = section.rpartition(".")
            if parent.rpartition(".")[2] in DEP_TABLES:
                found.setdefault((parent, name), lineno)
        elif m_key := KEY_RE.match(line):
            found.setdefault((section, m_key.group(1)), lineno)
    return found


def iter_dep_tables(data: dict[str, Any], is_root: bool):
    if is_root:
        ws_deps = data.get("workspace", {}).get("dependencies")
        if isinstance(ws_deps, dict):
            yield "workspace.dependencies", ws_deps
        return
    for table in DEP_TABLES:
        if isinstance(data.get(table), dict):
            yield table, data[table]
    for cfg, body in (data.get("target") or {}).items():
        if not isinstance(body, dict):
            continue
        for table in DEP_TABLES:
            if isinstance(body.get(table), dict):
                yield f"target.{cfg}.{table}", body[table]


FORBIDDEN_DEPS: dict[str, frozenset[str]] = {
    "libpachinko": frozenset({"libpachinko-py", "pachinko", "record-queue-py"}),
    "libpachinko-py": frozenset({"pachinko", "record-queue-py"}),
    "pachinko": frozenset({"libpachinko-py", "record-queue-py"}),
    "pocket": frozenset({"libpachinko", "libpachinko-py", "pachinko", "record-queue-py"}),
    "record-queue": frozenset(
        {"libpachinko", "libpachinko-py", "pachinko", "pocket", "record-queue-py"}
    ),
    "record-queue-py": frozenset({"libpachinko", "libpachinko-py", "pachinko", "pocket"}),
}

# Only the PyO3 crates may mirror [workspace.lints] instead of `workspace = true`,
# and only to set `rust.unsafe_code = "deny"` for PyO3 macro expansions.
ALLOWED_LINT_OVERRIDES: dict[str, dict[tuple[str, str], Any]] = {
    "libpachinko-py": {("rust", "unsafe_code"): "deny"},
    "record-queue-py": {("rust", "unsafe_code"): "deny"},
}


def check_lint_mirror(
    rel: str,
    crate_name: str,
    data: dict[str, Any],
    workspace_lints: dict[str, Any],
) -> list[str]:
    """Verify crates not inheriting workspace lints stay strictly in sync with them."""
    if not workspace_lints:
        return []
    lints = data.get("lints")
    if isinstance(lints, dict) and lints.get("workspace") is True:
        return []
    if not isinstance(lints, dict):
        return [f"{rel}: missing [lints] table; inherit `workspace = true`"]

    allowed = ALLOWED_LINT_OVERRIDES.get(crate_name, {})
    if not allowed:
        return [f"{rel}: {crate_name} must inherit `[lints] workspace = true`"]

    expected: dict[str, Any] = {
        section: dict(entries) if isinstance(entries, dict) else entries
        for section, entries in workspace_lints.items()
    }
    for (section, key), value in allowed.items():
        if isinstance(expected.get(section), dict):
            expected[section][key] = value

    errors: list[str] = []
    for section in sorted(set(expected) | set(lints)):
        exp_sec = expected.get(section)
        got_sec = lints.get(section)
        if not isinstance(exp_sec, dict) or not isinstance(got_sec, dict):
            if exp_sec != got_sec:
                errors.append(
                    f"{rel}: [lints.{section}] drifts from [workspace.lints.{section}]"
                )
            continue
        for key in sorted(set(exp_sec) | set(got_sec)):
            if exp_sec.get(key) != got_sec.get(key):
                errors.append(
                    f"{rel}: [lints.{section}].{key} is {got_sec.get(key)!r}, "
                    f"expected {exp_sec.get(key)!r} to match Cargo.toml [workspace.lints]"
                )
    return errors


def check_manifest(
    path: Path,
    rel: str,
    inherited: dict[str, Any],
    workspace_lints: dict[str, Any],
    *,
    is_root: bool,
    crate_name: str | None,
) -> list[str]:
    text = path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    lines = text.splitlines()
    line_map = find_dep_lines(lines)
    errors: list[str] = []
    forbidden = FORBIDDEN_DEPS.get(crate_name or "", frozenset())

    if not is_root and crate_name is not None:
        errors.extend(check_lint_mirror(rel, crate_name, data, workspace_lints))

    for section, deps in iter_dep_tables(data, is_root):
        for name, spec in deps.items():
            lineno = line_map.get((unquote(section), name))
            loc = f"{rel}:{lineno}" if lineno else rel

            source = inherited.get(name, spec) if isinstance(spec, dict) and spec.get("workspace") else spec
            pkg = source.get("package", name) if isinstance(source, dict) else name
            if pkg in forbidden:
                errors.append(
                    f"{loc}: {crate_name} must not depend on {pkg} in [{section}]; "
                    "keep crate dependencies acyclic and isolated"
                )

            if isinstance(spec, dict) and spec.get("workspace"):
                continue
            is_path = isinstance(spec, dict) and "path" in spec
            version = spec if isinstance(spec, str) else (spec.get("version") if isinstance(spec, dict) else None)
            if not is_path:
                if not isinstance(version, str) or not XYZ_RE.match(version):
                    errors.append(
                        f"{loc}: dependency '{name}' version {version!r} must be a bare 'x.y.z' caret requirement "
                        "(no operator, decision 0007)"
                    )
                if lineno is None or lineno < 2 or not lines[lineno - 2].lstrip().startswith("#"):
                    errors.append(
                        f"{loc}: dependency '{name}' is missing a decision-0007 rationale comment directly above it"
                    )
            elif version is not None and (not isinstance(version, str) or not XYZ_RE.match(version)):
                errors.append(
                    f"{loc}: path dependency '{name}' version {version!r} must be a bare 'x.y.z' requirement"
                )
    return errors


def check_repository(root: Path) -> list[str]:
    errors: list[str] = []
    root_toml = root / "Cargo.toml"
    inherited: dict[str, Any] = {}
    workspace_lints: dict[str, Any] = {}
    if root_toml.is_file():
        workspace = tomllib.loads(root_toml.read_text(encoding="utf-8")).get("workspace", {})
        inherited = workspace.get("dependencies", {})
        workspace_lints = workspace.get("lints", {}) if isinstance(workspace.get("lints"), dict) else {}
        errors.extend(check_manifest(root_toml, "Cargo.toml", {}, {}, is_root=True, crate_name=None))
    for manifest in sorted((root / "crates").glob("*/Cargo.toml")):
        rel = manifest.relative_to(root).as_posix()
        errors.extend(
            check_manifest(
                manifest,
                rel,
                inherited,
                workspace_lints,
                is_root=False,
                crate_name=manifest.parent.name,
            )
        )
    return errors


def main() -> int:
    errors = check_repository(Path.cwd())
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        return 1
    print("dependency-policy: all Cargo manifests satisfy decision 0007 and crate direction")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
