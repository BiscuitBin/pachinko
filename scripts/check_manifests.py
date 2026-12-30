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
SECTION_RE = re.compile(r"^\s*\[([^\]]+)\]\s*(?:#.*)?$")
KEY_RE = re.compile(r'^\s*(?:"([^"]+)"|\'([^\']+)\'|([A-Za-z0-9_-]+))\s*=')


def find_dep_lines(lines: list[str]) -> dict[tuple[str, str], int]:
    """Map `(section_header, dep_key)` to 1-based line numbers in a Cargo.toml."""
    section = ""
    found: dict[tuple[str, str], int] = {}
    for lineno, line in enumerate(lines, 1):
        m_sec = SECTION_RE.match(line)
        if m_sec:
            section = m_sec.group(1).strip()
            parts = [p.strip().strip("\"'") for p in section.split(".")]
            if len(parts) >= 2 and parts[-2] in DEP_TABLES:
                parent = ".".join(parts[:-1])
                found.setdefault((parent, parts[-1]), lineno)
            continue
        m_key = KEY_RE.match(line)
        if m_key and section:
            key = m_key.group(1) or m_key.group(2) or m_key.group(3)
            found.setdefault((section, key), lineno)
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


def check_manifest(path: Path, rel: str, *, is_root: bool, is_lib: bool) -> list[str]:
    text = path.read_text(encoding="utf-8")
    data = tomllib.loads(text)
    lines = text.splitlines()
    line_map = find_dep_lines(lines)
    errors: list[str] = []

    for section, deps in iter_dep_tables(data, is_root):
        for name, spec in deps.items():
            lineno = line_map.get((section, name))
            if lineno is None and section.startswith("target."):
                # Match quoted target cfg headers such as `[target.'cfg(...)'.dependencies]`.
                lineno = next(
                    (ln for (sec, key), ln in line_map.items() if key == name and sec.endswith(section.split(".")[-1])),
                    None,
                )
            loc = f"{rel}:{lineno}" if lineno else rel

            pkg = spec.get("package", name) if isinstance(spec, dict) else name
            if is_lib and pkg == "pachinko":
                errors.append(
                    f"{loc}: libpachinko must not depend on pachinko in [{section}]; "
                    "move shared code into libpachinko instead"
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
    if root_toml.is_file():
        errors.extend(check_manifest(root_toml, "Cargo.toml", is_root=True, is_lib=False))
    for manifest in sorted((root / "crates").glob("*/Cargo.toml")):
        rel = manifest.relative_to(root).as_posix()
        errors.extend(check_manifest(manifest, rel, is_root=False, is_lib=manifest.parent.name == "libpachinko"))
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
