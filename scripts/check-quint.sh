#!/bin/sh
# The `check-quint` gate: every Quint module under quint/ typechecks with the pinned CLI, and
# the offline Quint unit tests under scripts/tests/ pass: those of
# scripts/verify-quint-model.py, scripts/verify-quint.sh, this gate and the
# Quint jobs' wiring in ci.yml (decisions 0022 and 0031). Offline and read-only.
# No `verify` runs here, so a green gate says nothing about what the model checks.
#
# In order: (1) the CLI the `quint` recipe would run is the installed one and
# is the version tools/quint/package.json pins. None of the six paths
# check_cli in scripts/install-apalache.sh tests may be a symlink, and the
# entry point must be a regular file: node follows a link to another CLI
# whatever the package.json beside the package says. The version is the one
# the installed package records; the installed files are not hashed. (2) quint/
# holds no symlink and no *.qnt entry that is anything but a regular file:
# `find -type f` would pass over each in silence, and over every module behind
# a linked directory. (3) Each regular file named *.qnt typechecks, one
# `just quint typecheck <file>` a file, that command's output let through. The
# gate fails at the first file that fails and names it; the output above that
# line says why. The same walk counts the typechecks that passed, and the gate
# fails when there was none. (4) The offline standard-library Quint helper unit
# tests (`test_verify_quint*.py`) under scripts/tests/ run with `python -I -B`,
# failing if the temporary directory is not a writable directory or is inside a
# Git worktree, if scripts/tests/ holds a symlink, a non-regular
# `test_verify_quint*.py` file, or a `test_verify_quint*.py` whose name is not a
# Python module name (which discovery would skip in silence), if either
# scripts/tests/test_verify_quint_ceiling.py or
# scripts/tests/test_verify_quint_model.py is missing or runs no test, if the
# test count is not a whole number from 1 up, if any test fails or errors, or if
# any test is skipped, expected to fail, or unexpectedly passes (never counting
# skipped tests as passed). Other test files under scripts/tests/ (such as
# `test_ci_quint_exempt.py`, which runs as `just test-ci-changes`) are not run
# here. (5) Summary lines with the typecheck count, the version, and the test
# count.
#
# No file's name passes through a pipe or an unquoted expansion: find hands
# the names to a child shell as arguments. JSON and the helper tests run with
# pixi's python, first on the Justfile's PATH.
set -eu

project_root=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd -P)
cd "$project_root"

LC_ALL=C
export LC_ALL

manifest=tools/quint/package.json
cli=tools/quint/node_modules/@informalsystems/quint

fail() {
    printf 'check-quint: %s\n' "$*" >&2
    exit 1
}

# 1. The installed CLI is the pinned one.
command -v python >/dev/null 2>&1 ||
    fail "python, which reads the pins, is not on PATH; run the gate as just check-quint, in a worktree whose pixi environment is in place"
pin=$(python -I -B -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["dependencies"]["@informalsystems/quint"])' "$manifest" 2>/dev/null) ||
    fail "cannot read the @informalsystems/quint pin from $manifest"

for link in tools/quint/node_modules tools/quint/node_modules/@informalsystems "$cli" "$cli/dist" "$cli/dist/src" "$cli/dist/src/cli.js"; do
    [ ! -L "$link" ] ||
        fail "$link is a symlink, so the quint recipe could run another CLI than the one checked. Remove the symlink itself (not its target), then run just install-quint"
done
[ -f "$cli/dist/src/cli.js" ] ||
    fail "$cli/dist/src/cli.js, the entry point the quint recipe runs, is missing or not a regular file; run just install-quint"
installed=$(python -I -B -c 'import json, sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["version"])' "$cli/package.json" 2>/dev/null) ||
    fail "cannot read the installed Quint CLI's version from $cli/package.json; run just install-quint"
[ "$installed" = "$pin" ] ||
    fail "the installed Quint CLI is $installed, not the $pin that $manifest pins; run just install-quint"

# 2. There is something to check, and nothing the walk below would skip.
[ -d quint ] || fail "no .qnt file: quint/ is not a directory"
odd=$(find quint \( -type l -o \( -name '*.qnt' ! -type f \) \) -print) || fail "no .qnt file: cannot list quint/"
[ -z "$odd" ] ||
    fail "quint/ holds a symlink, or a *.qnt entry that is not a regular file, so no typecheck would read what is there: $odd"

# 3. Each file typechecks, in the one walk that also counts them: one mark a
# typecheck that passed, so the count never reads a name and never counts a
# file no typecheck read. The child stops at its first failure and names the
# file, and `{} +` makes find exit non-zero when the child did. Descriptor 3 is
# the gate's own stdout, where each typecheck's output goes; the substitution
# captures the marks alone.
exec 3>&1
marks=$(find quint -type f -name '*.qnt' -exec sh -c '
    for file do
        just quint typecheck "$file" >&3 || {
            printf "check-quint: %s does not typecheck\n" "$file" >&2
            exit 1
        }
        printf x
    done' sh {} +) || fail "not every .qnt file under quint/ typechecked"
exec 3>&-
count=${#marks}
[ "$count" -gt 0 ] || fail "no .qnt file under quint/"

# 4. The offline Quint unit tests (`test_verify_quint*.py` only; unrelated tests
# such as `test_ci_quint_exempt.py` run under their own recipes). They start the
# runner, which refuses a temporary directory inside a Git worktree, so that is
# said here first: the failure would otherwise read as a broken test. One that is
# no writable directory is refused first, since Python would pass over it to TEMP,
# TMP or another directory this never checked.
[ -d "${TMPDIR:-/tmp}" ] && [ -w "${TMPDIR:-/tmp}" ] ||
    fail "the temporary directory ${TMPDIR:-/tmp} is not a writable directory; set TMPDIR to one outside any worktree"
if env -u GIT_CONFIG_PARAMETERS -u GIT_CONFIG_COUNT -u GIT_DIR -u GIT_WORK_TREE -u GIT_INDEX_FILE \
    GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
    git -C "${TMPDIR:-/tmp}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    fail "the temporary directory ${TMPDIR:-/tmp} is inside a Git worktree, where the helper tests cannot run; set TMPDIR to a directory outside any worktree"
fi
[ -d scripts/tests ] && [ ! -L scripts/tests ] ||
    fail "scripts/tests is missing or a symlink"
odd_tests=$(find scripts/tests \( -type l -o \( -name 'test_verify_quint*.py' ! -type f \) \) -print) ||
    fail "cannot list scripts/tests/"
[ -z "$odd_tests" ] ||
    fail "scripts/tests/ holds a symlink or non-regular test file: $odd_tests"
[ -f scripts/tests/test_verify_quint_ceiling.py ] ||
    fail "scripts/tests/test_verify_quint_ceiling.py is missing"
[ -f scripts/tests/test_verify_quint_model.py ] ||
    fail "scripts/tests/test_verify_quint_model.py is missing"
helper_tests=$(TMPDIR="${TMPDIR:-/tmp}" python -I -B -c '
import os, re, sys, unittest
for root, _, files in os.walk("scripts/tests"):
    for name in sorted(files):
        if name.startswith("test_verify_quint") and name.endswith(".py"):
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name[:-3]):
                sys.stderr.write(
                    f"check-quint: {os.path.join(root, name)} is not a Python module name\n"
                )
                sys.exit(1)
suite = unittest.defaultTestLoader.discover(
    "scripts/tests", pattern="test_verify_quint*.py", top_level_dir="scripts/tests"
)
class Result(unittest.TextTestResult):
    ran_modules = set()
    def startTest(self, test):
        self.ran_modules.add(test.__class__.__module__)
        super().startTest(test)
result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1, resultclass=Result).run(suite)
if result.testsRun == 0 or not result.wasSuccessful():
    sys.exit(1)
if result.skipped or result.expectedFailures or result.unexpectedSuccesses:
    sys.stderr.write(
        "check-quint: refused non-passing helper tests: "
        f"skipped={len(result.skipped)}, "
        f"expectedFailures={len(result.expectedFailures)}, "
        f"unexpectedSuccesses={len(result.unexpectedSuccesses)}\n"
    )
    sys.exit(1)
for mod in ("test_verify_quint_ceiling", "test_verify_quint_model"):
    if mod not in result.ran_modules:
        sys.stderr.write(
            f"check-quint: scripts/tests/{mod}.py yielded no test\n"
        )
        sys.exit(1)
print(result.testsRun)
') || fail "helper unit tests under scripts/tests/ failed"
case $helper_tests in
    '' | 0* | *[!0-9]*)
        fail "helper unit tests returned an invalid test count: '$helper_tests'"
        ;;
esac

# 5. What ran.
printf 'check-quint: %s .qnt file(s) typecheck with Quint %s\n' "$count" "$installed"
printf 'check-quint: %s helper test(s) passed\n' "$helper_tests"
