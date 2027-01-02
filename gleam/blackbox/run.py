"""Run the black-box suite, its groups side by side.

Each test class is a group with a process of its own, so that no group waits for another
and none can leave anything behind in it. A group that finds no test, skips one or takes
too long has failed.

    python -B gleam/blackbox/run.py                 every group
    python -B gleam/blackbox/run.py Routes Order    these groups
    python -B gleam/blackbox/run.py --list          the names of all tests, and run none

`just gleam-blackbox` builds the program and the test launcher first.
"""

import os
import re
import signal
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
GROUP_LIMIT_S = 120
AT_ONCE = max(4, os.cpu_count() or 1)


def tests() -> list[unittest.TestCase]:
    """Every test that a run without arguments runs."""
    found: list[unittest.TestCase] = []
    suites = [unittest.TestLoader().discover(str(HERE))]
    while suites:
        for item in suites.pop():
            if isinstance(item, unittest.TestSuite):
                suites.append(item)
                continue
            if type(item).__module__ == "unittest.loader":  # A module that does not load.
                item.debug()
            found.append(item)
    return found


def groups() -> dict[str, str]:
    """The test classes that hold a test: their name, and where unittest finds them."""
    found: dict[str, str] = {}
    for kind in map(type, tests()):
        path = f"{kind.__module__}.{kind.__qualname__}"
        if found.setdefault(kind.__qualname__, path) != path:
            raise SystemExit(f"two groups are named {kind.__qualname__}")
    return found


def run_group(path: str) -> tuple[bool, str]:
    """Run one group. Returns whether it passed, and what it printed."""
    process = subprocess.Popen(
        [sys.executable, "-B", "-m", "unittest", "-v", path],
        cwd=HERE,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        encoding="utf-8",
        errors="replace",
        start_new_session=True,  # So that it and its programs can be ended together.
    )
    try:
        output, _ = process.communicate(timeout=GROUP_LIMIT_S)
    except BaseException as error:
        # The process group of the process that was just started, and of nothing else.
        os.killpg(process.pid, signal.SIGKILL)
        output, _ = process.communicate()
        if not isinstance(error, subprocess.TimeoutExpired):
            raise
        return False, f"{output}\nended after {GROUP_LIMIT_S} s\n"
    return process.returncode == 0 and ran_all(output), output


def ran_all(output: str) -> bool:
    """Whether at least one test ran and none was skipped."""
    ran = re.search(r"^Ran (\d+) tests? in", output, re.MULTILINE)
    return ran is not None and int(ran[1]) > 0 and "skipped=" not in output


def main(wanted: list[str]) -> int:
    if wanted == ["--list"]:
        for test in tests():
            print(f"{type(test).__qualname__}.{test.id().rpartition('.')[2]}")
        return 0
    known = groups()
    if unknown := set(wanted) - set(known):
        print(f"no such group: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    chosen = {name: path for name, path in known.items() if not wanted or name in wanted}
    if not chosen:
        print("found no test", file=sys.stderr)
        return 1
    started = time.monotonic()
    failed = []
    with ThreadPoolExecutor(AT_ONCE) as pool:
        for name, (passed, output) in zip(
            chosen, pool.map(run_group, chosen.values()), strict=True
        ):
            ran = re.search(r"^Ran .*$", output, re.MULTILINE)
            print(f"{'ok    ' if passed else 'FAILED'} {name}: {ran[0] if ran else 'no result'}")
            if not passed:
                failed.append(name)
                print(output)
    print(f"{len(chosen)} groups in {time.monotonic() - started:.1f} s, {len(failed)} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
