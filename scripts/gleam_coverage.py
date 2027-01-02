"""Report how many lines of each Gleam module the tests run.

A report, never a gate: no percentage fails it (Oracle ruling O10, decision
0044). It exits 1 only if a test fails or the run breaks. It works offline, reads
what `just gleam-build` compiled, and writes under gleam/build/coverage/ alone.
"""

from __future__ import annotations

from pathlib import Path
import json, subprocess, sys

PROJECT = Path(__file__).resolve().parents[1] / "gleam"
COMPILED = PROJECT / "build/dev/erlang"
OUTPUT = PROJECT / "build/coverage"
RUNNER = Path(__file__).with_name("gleam_coverage_ffi.erl")


def module_paths(folder: str) -> dict[str, Path]:
    """The source file of each Erlang module that the folder compiles to."""
    root = PROJECT / folder
    return {
        "@".join(path.relative_to(root).with_suffix("").parts) if path.suffix == ".gleam" else path.stem: path
        for path in sorted(root.rglob("*"))
        if path.suffix in (".gleam", ".erl")
    }


def run_tests(modules: list[str], tests: list[str], result: Path) -> int:
    request = OUTPUT / "request.json"
    beams = [str(COMPILED / "pachinko/ebin" / f"{module}.beam") for module in modules]
    request.write_text(json.dumps({"beams": beams, "tests": tests, "output": str(result)}), encoding="utf-8")
    subprocess.run(["erlc", "-Werror", "-o", str(OUTPUT), str(RUNNER)], check=True)
    libraries = [str(path) for path in sorted(COMPILED.glob("*/ebin"))]
    command = ["erl", "-noshell", "-pa", str(OUTPUT), *libraries, "-run", RUNNER.stem, "main", str(request)]
    return subprocess.run(command, cwd=PROJECT, check=False).returncode


def summary(path: Path, rows: list[list[int]]) -> str:
    # One source line can hold several counted lines; it ran if any of them did.
    ran = {line for line, calls in rows if calls}
    missed = sorted({line for line, _ in rows} - ran)
    text = f"{path.relative_to(PROJECT)}: {len(ran)} of {len(ran) + len(missed)} lines ran"
    return text + (f"; not run: {', '.join(map(str, missed))}" if missed else "")


def main() -> int:
    modules = module_paths("src")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    result = OUTPUT / "lines.json"
    result.unlink(missing_ok=True)
    status = run_tests(list(modules), list(module_paths("test")), result)
    if not result.is_file():
        print("gleam_coverage: the run ended before the report", file=sys.stderr)
        return 1
    lines = json.loads(result.read_text(encoding="utf-8"))
    report = "\n".join(summary(path, lines[module]) for module, path in modules.items())
    (OUTPUT / "coverage.txt").write_text(report + "\n", encoding="utf-8")
    print(report)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
