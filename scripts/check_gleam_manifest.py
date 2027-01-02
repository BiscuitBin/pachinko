"""Check gleam.toml, manifest.toml and the fetched Hex packages against each other.

Gleam 1.19 has no locked mode. `gleam build` and its siblings rewrite a
manifest.toml that disagrees with gleam.toml, fetch a package that is missing,
and exit 0 either way. Each Gleam recipe that needs packages runs this check
first, so that the gate neither rewrites a tracked file nor reaches the network.

Usage: check_gleam_manifest.py PROJECT [--before-fetch]

`--before-fetch` leaves out the fetched packages. Patterned on
scripts/checks/manifest_check.py in BiscuitBin/knarr.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import sys, tomllib

DEV_TABLES = ("dev-dependencies", "dev_dependencies")


class Unreadable(Exception):
    """The files cannot be compared at all."""


def load(path: Path) -> dict[str, Any]:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as error:
        raise Unreadable(f"{path}: {error}") from error


def declared_requirements(gleam: dict[str, Any]) -> dict[str, Any]:
    if all(table in gleam for table in DEV_TABLES):
        raise Unreadable("gleam.toml has both [dev-dependencies] and [dev_dependencies]; keep one")
    requirements: dict[str, Any] = {}
    for table in ("dependencies", *DEV_TABLES):
        requirements |= gleam.get(table, {})
    # A bare string in gleam.toml is a table with a version in manifest.toml.
    return {name: {"version": value} if isinstance(value, str) else value for name, value in requirements.items()}


def fetched_versions(packages: Path) -> dict[str, str]:
    index = packages / "packages.toml"
    versions = load(index)["packages"] if index.is_file() else {}
    return {name: version for name, version in versions.items() if (packages / name).is_dir()}


def differences(left: str, wanted: dict[str, Any], right: str, found: dict[str, Any]) -> list[str]:
    return [
        f"  {name}: {left} {wanted.get(name, 'has none')}, {right} {found.get(name, 'has none')}"
        for name in sorted(wanted.keys() | found.keys())
        if wanted.get(name) != found.get(name)
    ]


def check(project: Path, *, before_fetch: bool) -> list[str]:
    manifest = load(project / "manifest.toml")
    declared = declared_requirements(load(project / "gleam.toml"))
    if errors := differences("gleam.toml", declared, "manifest.toml", manifest.get("requirements", {})):
        return [*errors, "manifest.toml is stale: run pixi run --frozen gleam deps download in gleam/, "
                "or gleam deps update NAME if the new range excludes the locked version, and read the diff"]
    locked = {package["name"]: package["version"] for package in manifest["packages"]}
    needed = set(declared).union(*(package["requirements"] for package in manifest["packages"]))
    if missing := sorted(needed - set(locked)):
        return [f"  {name}: needed, but not under packages in manifest.toml" for name in missing]
    if before_fetch:
        return []
    if errors := differences("manifest.toml", locked, "build/packages", fetched_versions(project / "build/packages")):
        return [*errors, "the fetched Hex packages are not those of manifest.toml: run just sync"]
    return []


def main(arguments: list[str]) -> int:
    project, *options = arguments
    try:
        errors = check(Path(project), before_fetch=options == ["--before-fetch"])
    except Unreadable as error:
        print(f"check_gleam_manifest: {error}", file=sys.stderr)
        return 2
    for line in errors:
        print(line, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
