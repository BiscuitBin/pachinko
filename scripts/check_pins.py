"""Verify cross-file tool, hook, and GitHub Actions version pins stay in sync.

Checks:
- `.pre-commit-config.yaml`: lychee `rev:` comment matches both `LYCHEE_VERSION=` args.
- `.pre-commit-config.yaml` and `.pre-commit-fix.yaml`: every remote `rev:` is a
  40-hex SHA followed by a `# [prefix-]v...` version comment, and a repository
  named in both files has one `rev:`.
- `.github/**/*.yml` and `.yaml`: every remote `uses:` is pinned to a 40-hex SHA
  followed by a `# v...` version comment.
- `pyproject.toml` `requires-pixi` floor (`>=`) is satisfied by `pixi-version` in
  `.github/actions/setup/action.yml`.
- `pyproject.toml` `cargo-nextest` pin equals `nextest-version` in `.config/nextest.toml`.
"""

from __future__ import annotations

from pathlib import Path
import re, sys, tomllib

REV_RE = re.compile(r"^\s*rev:\s*(.+?)\s*$")
HEX_REV_RE = re.compile(r"^[0-9a-f]{40}\s+#\s+(?:[a-z][a-z0-9-]*-)?v\d")
USES_RE = re.compile(r"""^[^#]*?\buses:\s*["']?([^\s"'},]+)["']?[\s}]*(#.*)?$""")
HEX_USES_RE = re.compile(r"^[^@\s]+@[0-9a-f]{40} #\s+v\d")
REPO_RE = re.compile(r"^\s*-\s*repo:\s*(https\S+)")
LYCHEE_REV_RE = re.compile(r"^[0-9a-f]{40}\s+#\s+lychee-v(\d+\.\d+\.\d+)\s*$")
LYCHEE_ARG_RE = re.compile(r"LYCHEE_VERSION=(\d+\.\d+\.\d+)")
PIXI_VER_RE = re.compile(r"^\s*pixi-version:\s*v?(\d+\.\d+\.\d+)\s*$")


def ver_tuple(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.lstrip("v>=~ ").split("."))


def check_hooks(root: Path, errors: list[str]) -> None:
    revs: dict[str, str] = {}
    repo = ""
    for name in (".pre-commit-config.yaml", ".pre-commit-fix.yaml"):
        path = root / name
        if not path.is_file():
            continue
        lines = path.read_text(encoding="utf-8").splitlines()
        lychee_rev_ver: str | None = None
        lychee_args: list[tuple[int, str]] = []
        in_lychee_repo = False
        for lineno, line in enumerate(lines, 1):
            if r := REPO_RE.match(line):
                repo = r.group(1)
            if "repo:" in line:
                in_lychee_repo = "lycheeverse/lychee" in line
            if (m := REV_RE.match(line)):
                val = m.group(1)
                if not HEX_REV_RE.match(val):
                    errors.append(f"{name}:{lineno}: rev '{val}' must be a 40-hex SHA followed by '# v...'")
                if revs.setdefault(repo, val) != val:
                    errors.append(f"{name}:{lineno}: {repo} is at '{val}' here and '{revs[repo]}' in .pre-commit-config.yaml; use one rev")
                if in_lychee_repo and (lm := LYCHEE_REV_RE.match(val)):
                    lychee_rev_ver = lm.group(1)
            if not line.lstrip().startswith("#"):
                for am in LYCHEE_ARG_RE.finditer(line):
                    lychee_args.append((lineno, am.group(1)))
        if name == ".pre-commit-config.yaml":
            if lychee_rev_ver is None:
                errors.append(f"{name}: missing lychee rev comment '# lychee-vX.Y.Z'")
            elif len(lychee_args) != 2:
                errors.append(f"{name}: expected 2 LYCHEE_VERSION= entries, found {len(lychee_args)}")
            else:
                for lineno, arg_ver in lychee_args:
                    if arg_ver != lychee_rev_ver:
                        errors.append(f"{name}:{lineno}: LYCHEE_VERSION={arg_ver} disagrees with lychee rev comment {lychee_rev_ver}")


def check_github_uses(root: Path, errors: list[str]) -> None:
    gh = root / ".github"
    if not gh.is_dir():
        return
    files = sorted(p for p in gh.rglob("*") if p.suffix in (".yml", ".yaml") and p.is_file())
    for path in files:
        rel = path.relative_to(root).as_posix()
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if (m := USES_RE.match(line)):
                val = f"{m.group(1)} {m.group(2) or ''}".strip()
                if val.startswith("./"):
                    continue
                if not HEX_USES_RE.match(val):
                    errors.append(f"{rel}:{lineno}: remote uses '{val}' must be a 40-hex SHA followed by '# v...'")


def check_tool_pairs(root: Path, errors: list[str]) -> None:
    py = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))
    pixi_ws = py.get("tool", {}).get("pixi", {}).get("workspace", {})
    pixi_deps = py.get("tool", {}).get("pixi", {}).get("dependencies", {})

    req_pixi = pixi_ws.get("requires-pixi", "")
    setup = root / ".github/actions/setup/action.yml"
    setup_ver = next((m.group(1) for line in setup.read_text(encoding="utf-8").splitlines() if (m := PIXI_VER_RE.match(line))), None)
    if not req_pixi.startswith(">=") or setup_ver is None:
        errors.append("pyproject.toml / .github/actions/setup/action.yml: missing requires-pixi floor or pixi-version")
    elif ver_tuple(setup_ver) < ver_tuple(req_pixi):
        errors.append(f".github/actions/setup/action.yml: pixi-version v{setup_ver} is below pyproject.toml requires-pixi {req_pixi}")

    nextest_pin = str(pixi_deps.get("cargo-nextest", "")).removeprefix("==")
    nextest_toml = tomllib.loads((root / ".config/nextest.toml").read_text(encoding="utf-8"))
    nextest_cfg = str(nextest_toml.get("nextest-version", ""))
    if not nextest_pin or nextest_pin != nextest_cfg:
        errors.append(f".config/nextest.toml: nextest-version {nextest_cfg!r} must equal pyproject.toml cargo-nextest {nextest_pin!r}")


def check_repository(root: Path) -> list[str]:
    errors: list[str] = []
    check_hooks(root, errors)
    check_github_uses(root, errors)
    check_tool_pairs(root, errors)
    return errors


def main() -> int:
    errors = check_repository(Path.cwd())
    for err in errors:
        print(err, file=sys.stderr)
    if errors:
        return 1
    print("check-pins: all workflow, hook, pixi, and nextest pins are in sync")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
