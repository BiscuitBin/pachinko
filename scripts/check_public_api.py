"""Verify public-API invariants for `libpachinko`, `pachinko`, `record-queue`, and `pocket` via rustdoc JSON.

Runs `cargo rustdoc` with `RUSTC_BOOTSTRAP=1` set only for that subprocess,
targeting `target/public-api` so other cargo gates are undisturbed. Also probes
`tests/fixtures/public-api-violation` and fails unless every rule fires once.
A generic type may be `Send`, `Sync` or `Clone` only when its parameters are.
Constants and type aliases need no doc example.
"""

from __future__ import annotations

from collections import Counter
import json, os, re, subprocess, sys
from pathlib import Path
from typing import Any

EXPECTED_FORMAT_VERSION = 61
TARGET_DIR = Path("target/public-api")
FIXTURE_MANIFEST = Path("tests/fixtures/public-api-violation/Cargo.toml")
WORK_CRATES = ("libpachinko", "pachinko", "record-queue", "pocket")
RULES = ("not-send", "not-sync", "not-clone", "lifetime-param", "error-not-enum", "missing-doc-example")
FENCE_RE = re.compile(r"^(`{3,}|~{3,})(.*)$")
ASSERT_RE = re.compile(r"\bassert(?:_eq|_ne|_matches)?!")
NON_RUST_TAGS = frozenset({"allium", "bash", "console", "diff", "http", "ignore", "json", "just", "markdown", "md", "mermaid", "no_run", "python", "sh", "text", "toml", "yaml", "yml"})


def build_rustdoc_json(crate: str, *, manifest: Path | None = None) -> dict[str, Any]:
    cmd = ["cargo", "rustdoc", "--lib", "--all-features", "--locked", "--offline", "--target-dir", str(TARGET_DIR)]
    cmd += ["--manifest-path", str(manifest)] if manifest else ["-p", crate]
    cmd += ["--", "-Zunstable-options", "--output-format", "json"]
    env = {**os.environ, "RUSTC_BOOTSTRAP": "1"}
    res = subprocess.run(cmd, env=env, check=False, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"cargo rustdoc failed for {crate}:\n{(res.stderr or res.stdout).strip()}")
    json_path = TARGET_DIR / "doc" / f"{crate.replace('-', '_')}.json"
    data = json.loads(json_path.read_text(encoding="utf-8"))
    ver = data.get("format_version")
    if ver != EXPECTED_FORMAT_VERSION:
        raise RuntimeError(
            f"rustdoc JSON format_version is {ver}, expected {EXPECTED_FORMAT_VERSION}; "
            "update EXPECTED_FORMAT_VERSION and schema checks in scripts/check_public_api.py"
        )
    return data


def has_asserting_doc_example(docs: str | None) -> bool:
    fence = ""  # the open fence's marker, empty outside a fence
    is_rust = False
    for line in (docs or "").splitlines():
        text = line.strip()
        marker = FENCE_RE.match(text)
        if fence:
            if text.startswith(fence) and not text.strip(fence[0]):
                fence = ""
            elif is_rust and not text.startswith("//") and ASSERT_RE.search(text):
                return True
        elif marker:
            fence = marker.group(1)
            tags = {tag.lower() for tag in re.split(r"[,\s]+", marker.group(2)) if tag}
            is_rust = not (tags & NON_RUST_TAGS)
    return False


def positive_traits(item: dict[str, Any], index: dict[str, Any], paths: dict[str, Any], kind: str) -> set[str]:
    traits: set[str] = set()
    for impl_id in item["inner"][kind].get("impls", []):
        imp_item = index.get(str(impl_id))
        if not imp_item:
            continue
        imp = imp_item["inner"]["impl"]
        tr = imp.get("trait")
        if tr and not imp.get("is_negative", False):
            full = "::".join(paths.get(str(tr["id"]), {}).get("path", [tr["path"]]))
            traits.add(full)
    return traits


def collect_public_items(data: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    index, root_id = data["index"], str(data["root"])
    seen: set[str] = set()
    found: list[tuple[str, dict[str, Any]]] = []

    def walk(item_id: str, prefix: str) -> None:
        if item_id in seen or item_id not in index:
            return
        seen.add(item_id)
        item = index[item_id]
        if item.get("crate_id") != 0:
            return
        inner = item["inner"]
        kind = next(iter(inner))
        name = item.get("name") or ""
        qual = f"{prefix}::{name}" if prefix and name else (name or prefix)
        if kind == "module":
            for child in inner["module"]["items"]:
                walk(str(child), qual)
        elif kind == "use":
            target = inner["use"].get("id")
            if target is not None:
                walk(str(target), prefix)
        elif kind in ("struct", "enum", "union", "trait", "function"):
            found.append((qual, item))
            if kind in ("struct", "enum", "union"):
                for impl_id in inner[kind].get("impls", []):
                    imp_item = index.get(str(impl_id))
                    if imp_item and imp_item["inner"]["impl"].get("trait") is None:
                        for mid in imp_item["inner"]["impl"].get("items", []):
                            m = index.get(str(mid))
                            if m and next(iter(m["inner"])) == "function":
                                found.append((f"{qual}::{m.get('name')}", m))
            elif kind == "trait":
                for mid in inner["trait"].get("items", []):
                    m = index.get(str(mid))
                    if m and next(iter(m["inner"])) == "function":
                        found.append((f"{qual}::{m.get('name')}", m))

    walk(root_id, "")
    return found


def check_crate(data: dict[str, Any]) -> list[tuple[str, str]]:
    index, paths = data["index"], data["paths"]
    findings: list[tuple[str, str]] = []
    for qual, item in collect_public_items(data):
        kind = next(iter(item["inner"]))
        if kind in ("struct", "enum"):
            traits = positive_traits(item, index, paths, kind)
            if "core::marker::Send" not in traits:
                findings.append(("not-send", f"{qual}: public {kind} must implement Send"))
            if "core::marker::Sync" not in traits:
                findings.append(("not-sync", f"{qual}: public {kind} must implement Sync"))
            if "core::clone::Clone" not in traits:
                findings.append(("not-clone", f"{qual}: public {kind} must implement Clone"))
            params = item["inner"][kind]["generics"]["params"]
            if any("lifetime" in p.get("kind", {}) for p in params):
                findings.append(("lifetime-param", f"{qual}: public {kind} must not have a lifetime parameter"))
        if kind in ("struct", "union"):
            traits = positive_traits(item, index, paths, kind)
            if "core::error::Error" in traits or "std::error::Error" in traits:
                findings.append(("error-not-enum", f"{qual}: public std::error::Error type must be an enum"))
        if kind in ("struct", "enum", "trait", "function") and not has_asserting_doc_example(item.get("docs")):
            findings.append(("missing-doc-example", f"{qual}: public {kind} needs a Rust doc example with an assertion"))
    return findings


def main() -> int:
    errors: list[str] = []
    try:
        for crate in WORK_CRATES:
            data = build_rustdoc_json(crate)
            for rule, msg in check_crate(data):
                errors.append(f"{crate} [{rule}]: {msg}")

        fixture_data = build_rustdoc_json("public-api-violation", manifest=FIXTURE_MANIFEST)
        counts = Counter(rule for rule, _ in check_crate(fixture_data))
        for rule in RULES:
            if counts[rule] != 1:
                errors.append(
                    f"{FIXTURE_MANIFEST.parent} [{rule}]: expected 1 violation on fixture, got {counts[rule]}; "
                    "keep one failing item per rule in tests/fixtures/public-api-violation/src/lib.rs"
                )
    except RuntimeError as exc:
        print(f"public-api: {exc}", file=sys.stderr)
        return 1

    if errors:
        for err in errors:
            print(err, file=sys.stderr)
        return 1
    print(f"public-api: verified {', '.join(WORK_CRATES)} and {len(RULES)} fixture probes (format_version {EXPECTED_FORMAT_VERSION})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
