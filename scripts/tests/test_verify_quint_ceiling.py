"""Offline unit tests for T67: Quint job ceiling, cost-aware pass and mutant cuts, and CI wiring.

Run by scripts/check-quint.sh through `just check-quint` using pixi's Python.
Standard library only; the live model is read through `just quint parse`, the
pinned Quint CLI gate 21 typechecks with, as the runner reads it.
"""

import ast
import copy
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HELPER = os.path.join(REPO_ROOT, "scripts", "verify-quint-model.py")
RUNNER = os.path.join(REPO_ROOT, "scripts", "verify-quint.sh")
CHECK_QUINT = os.path.join(REPO_ROOT, "scripts", "check-quint.sh")
CI_WORKFLOW = os.path.join(REPO_ROOT, ".github", "workflows", "ci.yml")
JUSTFILE = os.path.join(REPO_ROOT, "Justfile")
MODEL_QNT = os.path.join(REPO_ROOT, "quint", "pachinko.qnt")
BOUNDS = os.path.join(REPO_ROOT, "quint", "verify.txt")
COSTS_FILE = os.path.join(REPO_ROOT, "quint", "costs.txt")
MUTANTS_DIR = os.path.join(REPO_ROOT, "quint", "mutants")

EXPECTED_CEILING_SECONDS = 1170

START_STEP = {
    "name": "Record job start time",
    "run": 'date +%s > "$RUNNER_TEMP/quint-job-start"',
}
CEILING_STEPS = {
    "quint-part": {
        "name": "Check job elapsed ceiling",
        "run": 'just check-quint-ceiling "$PART" "$RUNNER_TEMP/quint-job-start"',
        "env": {"PART": "${{ matrix.part }}"},
    },
    "quint": {
        "name": "Check job elapsed ceiling",
        "run": 'just check-quint-ceiling quint "$RUNNER_TEMP/quint-job-start"',
    },
}
VERIFY_STEPS = {
    "quint-part": {
        "run": 'just verify-quint-part "$PART" "$RUNNER_TEMP"',
        "env": {"PART": "${{ matrix.part }}"},
    },
    "quint": {"run": 'just verify-quint-join "$RUNNER_TEMP/quint-receipts"'},
}


def matrix_parts(text):
    """Return quint-part's matrix entries, refusing any line not written `- <part>`."""
    block = re.search(r"(?ms)^        part:\n(.*?)^    steps:$", text)
    if block is None:
        raise AssertionError("no quint-part matrix found")
    parts = []
    for line in block.group(1).splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        entry = re.fullmatch(r"          - (pachinko_[a-z0-9_]+\.[a-z0-9-]+)", line)
        if entry is None:
            raise AssertionError(f"matrix line is not a bare part name: {line!r}")
        parts.append(entry.group(1))
    if len(parts) != len(set(parts)):
        raise AssertionError("a quint-part matrix entry is listed twice")
    return parts


def run_helper(*args):
    """Run scripts/verify-quint-model.py via subprocess with -I -B."""
    return subprocess.run(
        [sys.executable, "-I", "-B", HELPER, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def write_text(path, content):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(content)


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines()


def parse_model_json(path, out_path):
    """Parse a Quint file to JSON via `just quint parse` (offline, pinned CLI)."""
    res = subprocess.run(
        ["just", "quint", "parse", path, f"--out={out_path}"],
        cwd=REPO_ROOT,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        check=False,
    )
    if res.returncode != 0:
        raise AssertionError(f"{path} does not parse:\n{res.stdout}{res.stderr}")


def read_model_json(path):
    """Return the parsed JSON object of a Quint file via `just quint parse`."""
    with tempfile.TemporaryDirectory() as tmp:
        parsed = os.path.join(tmp, "model.json")
        parse_model_json(path, parsed)
        with open(parsed, encoding="utf-8") as handle:
            return json.load(handle)


def read_model_lists(path):
    """Return the model's (instances, properties) as the runner reads them.

    `just quint parse`, then the helper's `lists`, so a type annotation, a local
    `val` or a comment reads as the runner reads it. The pinned Quint CLI is the
    one gate 21 typechecks with; parse is offline.
    """
    with tempfile.TemporaryDirectory() as tmp:
        parsed = os.path.join(tmp, "model.json")
        lists = os.path.join(tmp, "lists")
        parse_model_json(path, parsed)
        res = run_helper("lists", parsed, lists)
        if res.returncode != 0:
            raise AssertionError(res.stdout)
        rows = read_lines(lists)
    instances = [row[len("instance "):] for row in rows if row.startswith("instance ")]
    properties = [row[len("property "):] for row in rows if row.startswith("property ")]
    return instances, properties


def _require_quint_expr(node, context):
    """Fail closed unless `node` is a well-formed Quint IR expression dict."""
    if not isinstance(node, dict) or not isinstance(node.get("kind"), str) or not node["kind"]:
        raise AssertionError(f"{context}: unreadable expression shape: {node!r}")
    kind = node["kind"]
    if kind == "app":
        opcode = node.get("opcode")
        args = node.get("args")
        if not isinstance(opcode, str) or not opcode or not isinstance(args, list):
            raise AssertionError(f"{context}: malformed app node: {node!r}")
    elif kind == "let":
        opdef = node.get("opdef")
        body = node.get("expr")
        if (
            not isinstance(opdef, dict)
            or opdef.get("kind") != "def"
            or not isinstance(opdef.get("expr"), dict)
            or not isinstance(body, dict)
        ):
            raise AssertionError(f"{context}: malformed let node: {node!r}")
    elif kind == "lambda":
        if not isinstance(node.get("expr"), dict):
            raise AssertionError(f"{context}: malformed lambda node: {node!r}")
    elif kind == "name":
        name = node.get("name")
        if not isinstance(name, str) or not name:
            raise AssertionError(f"{context}: malformed name node: {node!r}")
    elif kind in ("bool", "int", "str"):
        if "value" not in node:
            raise AssertionError(f"{context}: malformed {kind} literal node: {node!r}")
    else:
        raise AssertionError(f"{context}: unknown expression kind {kind!r}")
    return node


def _contains_action_any(expr, context):
    """Return True if any node in `expr` is an `actionAny`, validating every shape."""
    node = _require_quint_expr(expr, context)
    kind = node["kind"]
    if kind == "app":
        if node["opcode"] == "actionAny":
            return True
        return any(_contains_action_any(arg, context) for arg in node["args"])
    if kind == "let":
        return (
            _contains_action_any(node["opdef"]["expr"], context)
            or _contains_action_any(node["expr"], context)
        )
    if kind == "lambda":
        return _contains_action_any(node["expr"], context)
    return False


def _find_dispatch_anys(expr, context="action step"):
    """Collect `actionAny` nodes at the dispatch level of `action step`.

    Peels `let` bindings (refusing any `actionAny` hidden in a binding's right-hand
    side) and descends through `actionAll` conjunctions without descending into the
    arms of an `actionAny` it finds. Any other operator at the dispatch level that
    hides a nested `actionAny` raises.
    """
    node = _require_quint_expr(expr, context)
    kind = node["kind"]
    if kind == "let":
        if _contains_action_any(node["opdef"]["expr"], f"{context} let binding"):
            raise AssertionError(f"{context}: actionAny hidden inside let binding")
        return _find_dispatch_anys(node["expr"], context)
    if kind == "app":
        opcode = node["opcode"]
        args = node["args"]
        if opcode == "actionAny":
            if not args:
                raise AssertionError(f"{context}: actionAny has no arms")
            for arm in args:
                _require_quint_expr(arm, f"{context} any arm")
            return [node]
        if opcode == "actionAll":
            if not args:
                raise AssertionError(f"{context}: actionAll has no conjuncts")
            anys = []
            for arg in args:
                anys.extend(_find_dispatch_anys(arg, context))
            return anys
        if _contains_action_any(node, context):
            raise AssertionError(
                f"{context}: actionAny nested inside {opcode!r} at dispatch level"
            )
        return []
    return []


def _find_step_dispatch_any(data):
    """Return the unique top-level `actionAny` node of `action step` in `pachinko`."""
    if not isinstance(data, dict):
        raise AssertionError(f"parsed model is not a JSON object: {type(data).__name__}")
    if data.get("errors"):
        raise AssertionError(f"parsed model records errors: {data['errors']!r}")
    modules = data.get("modules")
    if not isinstance(modules, list) or not all(isinstance(m, dict) for m in modules):
        raise AssertionError("parsed model has no list of module objects")
    matches = [m for m in modules if m.get("name") == "pachinko"]
    if len(matches) != 1:
        raise AssertionError(f"expected 1 module named pachinko, found {len(matches)}")
    decls = matches[0].get("declarations")
    if not isinstance(decls, list) or not all(isinstance(d, dict) for d in decls):
        raise AssertionError("module pachinko has no list of declaration objects")
    steps = [d for d in decls if d.get("kind") == "def" and d.get("name") == "step"]
    if len(steps) != 1:
        raise AssertionError(f"expected 1 def named step in module pachinko, found {len(steps)}")
    step = steps[0]
    if step.get("qualifier") != "action":
        raise AssertionError(
            f"step in module pachinko has qualifier {step.get('qualifier')!r}, expected 'action'"
        )
    step_expr = step.get("expr")
    if not isinstance(step_expr, dict):
        raise AssertionError("action step in module pachinko has no expression object")
    if step_expr.get("kind") == "lambda":
        raise AssertionError("action step in module pachinko is parameterized (lambda)")
    anys = _find_dispatch_anys(step_expr)
    if len(anys) == 0:
        raise AssertionError("action step in module pachinko has no any block at its top level")
    if len(anys) > 1:
        raise AssertionError(
            f"action step in module pachinko has {len(anys)} any blocks at its top level, expected 1"
        )
    return anys[0]


def _arm_direct_calls(expr, context="first arm of step's any"):
    """Return opcodes directly called along an arm's `let`/`actionAll` spine.

    Does not descend into arguments of non-`actionAll` calls (such as `assign`,
    `ite`, a wrapper call, or another action) or into `let` binding right-hand
    sides: naming `release` only inside another call does not make `release`
    the arm's top-level action.
    """
    node = _require_quint_expr(expr, context)
    kind = node["kind"]
    if kind == "let":
        return _arm_direct_calls(node["expr"], context)
    if kind == "app":
        opcode = node["opcode"]
        if opcode == "actionAll":
            if not node["args"]:
                raise AssertionError(f"{context}: actionAll has no conjuncts")
            calls = []
            for arg in node["args"]:
                calls.extend(_arm_direct_calls(arg, context))
            return calls
        return [opcode]
    return []


def validate_step_release_first(data):
    """Fail unless the first arm of `action step`'s `any` in `pachinko` directly calls `release`."""
    dispatch_any = _find_step_dispatch_any(data)
    first_arm = dispatch_any["args"][0]
    if _contains_action_any(first_arm, "first arm of step's any"):
        raise AssertionError("first arm of step's any contains a nested any block")
    direct_calls = _arm_direct_calls(first_arm)
    if "release" not in direct_calls:
        raise AssertionError(
            f"first arm of step's any must directly call release, got direct calls: {direct_calls!r}"
        )


def _strip_inline_comment(value):
    in_single = False
    in_double = False
    for index, ch in enumerate(value):
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if index == 0 or value[index - 1].isspace():
                return value[:index].rstrip()
    return value.rstrip()


def _unquote(value):
    cleaned = _strip_inline_comment(value.strip())
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in ("'", '"'):
        return cleaned[1:-1]
    return cleaned


def parse_workflow_job(text, job_name):
    """Parse one job's top-level keys and step list from a GitHub Actions YAML file."""
    lines = text.splitlines()
    jobs_idx = None
    for idx, line in enumerate(lines):
        if line == "jobs:":
            jobs_idx = idx
            break
    if jobs_idx is None:
        raise AssertionError("workflow has no top-level 'jobs:'")

    job_start = None
    job_end = len(lines)
    target = f"  {job_name}:"
    for idx in range(jobs_idx + 1, len(lines)):
        line = lines[idx]
        if line and not line.startswith(" ") and not line.startswith("#"):
            if job_start is not None:
                job_end = idx
            break
        if re.match(r"^  [A-Za-z0-9_-]+:\s*$", line):
            if job_start is not None:
                job_end = idx
                break
            if line.rstrip() == target:
                job_start = idx
    if job_start is None:
        raise AssertionError(f"workflow has no job {job_name!r}")

    job_keys = {}
    steps = []
    in_steps = False
    current_step = None
    current_map_key = None
    map_indent = None

    for raw in lines[job_start + 1 : job_end]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if indent == 4:
            in_steps = stripped == "steps:"
            current_step = None
            current_map_key = None
            if not in_steps and ":" in stripped:
                key, val = stripped.split(":", 1)
                job_keys[key.strip()] = _unquote(val)
            continue
        if not in_steps:
            continue
        if indent == 6 and stripped.startswith("- "):
            current_step = {}
            steps.append(current_step)
            current_map_key = None
            map_indent = None
            rest = stripped[2:].strip()
            if ":" in rest:
                key, val = rest.split(":", 1)
                key = key.strip()
                val_s = _strip_inline_comment(val.strip())
                if val_s == "":
                    current_step[key] = {}
                    current_map_key = key
                    map_indent = 10
                else:
                    current_step[key] = _unquote(val)
            continue
        if current_step is None:
            continue
        if indent == 8 and ":" in stripped:
            current_map_key = None
            map_indent = None
            key, val = stripped.split(":", 1)
            key = key.strip()
            val_s = _strip_inline_comment(val.strip())
            if val_s == "":
                current_step[key] = {}
                current_map_key = key
                map_indent = 10
            else:
                current_step[key] = _unquote(val)
        elif current_map_key is not None and indent >= (map_indent or 10) and ":" in stripped:
            key, val = stripped.split(":", 1)
            current_step[current_map_key][key.strip()] = _unquote(val)

    return job_keys, steps


def validate_ci_ceiling_wiring(text):
    """Validate that quint-part and quint wire the start-time and ceiling steps strictly."""
    for job_name in ("quint-part", "quint"):
        job_keys, steps = parse_workflow_job(text, job_name)
        if "continue-on-error" in job_keys:
            raise AssertionError(f"{job_name} sets continue-on-error")
        if len(steps) < 3:
            raise AssertionError(f"{job_name} has too few steps: {len(steps)}")

        blocks = [i for i, step in enumerate(steps) if step.get("run", "")[:1] in ("|", ">")]
        if blocks:
            # parse_workflow_job reads one-line runs alone, so a block would hide its text.
            raise AssertionError(f"{job_name}: steps {blocks} use a block run; keep each to one line")

        if steps[0] != START_STEP:
            raise AssertionError(f"{job_name} first step must be {START_STEP!r}, got {steps[0]!r}")
        if steps[-1] != CEILING_STEPS[job_name]:
            raise AssertionError(
                f"{job_name} last step must be {CEILING_STEPS[job_name]!r}, got {steps[-1]!r}"
            )
        start_file_steps = [i for i, step in enumerate(steps) if "quint-job-start" in str(step)]
        if start_file_steps != [0, len(steps) - 1]:
            raise AssertionError(
                f"{job_name}: only the first and last steps may name quint-job-start, "
                f"got steps {start_file_steps}"
            )

        checkout_indices = [
            i for i, step in enumerate(steps) if step.get("uses", "").startswith("actions/checkout@")
        ]
        if not checkout_indices or checkout_indices[0] <= 0:
            raise AssertionError(f"{job_name} start-time step must come before actions/checkout")

        if job_name == "quint-part":
            upload_indices = [
                i
                for i, step in enumerate(steps)
                if step.get("uses", "").startswith("actions/upload-artifact@")
            ]
            if len(upload_indices) != 1:
                raise AssertionError(f"quint-part must have 1 upload-artifact step, got {upload_indices}")
            upload_idx = upload_indices[0]
            if upload_idx >= len(steps) - 1:
                raise AssertionError("quint-part ceiling step must run after upload-artifact")
            upload_with = steps[upload_idx].get("with", {})
            if upload_with.get("overwrite") != "true":
                raise AssertionError(
                    f"quint-part upload-artifact must set overwrite: true, got {upload_with!r}"
                )
            verify_indices = [
                i for i, step in enumerate(steps) if step == VERIFY_STEPS[job_name]
            ]
            clean_indices = [
                i for i, step in enumerate(steps) if step.get("run", "") == "just check-clean"
            ]
            if not verify_indices or not clean_indices or not (verify_indices[0] < clean_indices[0] < upload_idx):
                raise AssertionError("quint-part must run verify-quint-part, check-clean, then upload-artifact")
        else:
            join_indices = [
                i for i, step in enumerate(steps) if step == VERIFY_STEPS[job_name]
            ]
            clean_indices = [
                i for i, step in enumerate(steps) if step.get("run", "") == "just check-clean"
            ]
            if not join_indices or not clean_indices or not (join_indices[0] < clean_indices[0] < len(steps) - 1):
                raise AssertionError("quint must run verify-quint-join, check-clean, then ceiling")


CHECK_JOB_QUINT_CLAUSE = (
    "          !((needs.quint-part.result == 'success' && needs.quint.result == 'success') ||\n"
    "          (github.event_name == 'pull_request' && needs.changes.outputs.quint == 'false'"
    " && needs.quint-part.result == 'skipped' && needs.quint.result == 'skipped'))\n"
)


def validate_check_aggregate(text):
    """Refuse a `check` job that could stay green while a Quint leg or the join failed.

    Review T67-5's C03: the negative control showed a failed leg turning `check` red at
    26 legs only, so this pins the aggregate's failure path statically: `check` needs
    both Quint jobs, runs `if: always()`, and has one step that runs `exit 1` unless both
    succeeded (or both were skipped on a pull request whose changes owe no Quint run).
    """
    head = "\n  check:\n"
    start = text.find(head)
    if start < 0:
        raise AssertionError("no check job")
    job = text[start + 1 :]
    later = re.search(r"(?m)^  [A-Za-z0-9_-]+:$", job[len(head) - 1 :])
    if later is not None:
        job = job[: len(head) - 1 + later.start()]
    needs = re.search(r"(?m)^    needs: \[(.*)\]$", job)
    named = {name.strip() for name in needs.group(1).split(",")} if needs else set()
    if not {"changes", "quint-part", "quint"} <= named:
        raise AssertionError(f"check must need changes, quint-part and quint, got {sorted(named)}")
    if not re.search(r"(?m)^    if: always\(\)$", job):
        raise AssertionError("check must run if: always()")
    if "continue-on-error" in job:
        raise AssertionError("check must not continue on error")
    parts = job.split("\n    steps:\n", 1)
    if len(parts) != 2:
        raise AssertionError("check has no steps")
    body = parts[1]
    if len(re.findall(r"(?m)^      - ", body)) != 1:
        raise AssertionError("check must have exactly one step")
    if not body.startswith("      - if: >-\n          ${{\n"):
        raise AssertionError("check's step must open with its if: expression")
    clause = body.find(CHECK_JOB_QUINT_CLAUSE)
    close = body.find("          }}\n")
    if clause < 0 or close < clause:
        raise AssertionError("check's if: must hold the Quint clause exactly")
    if not body[close:] == "          }}\n        run: exit 1\n":
        raise AssertionError("check's step must end with run: exit 1")


class TestCeilingSubcommand(unittest.TestCase):
    def test_limit_constant_in_helper_is_1170(self):
        with open(HELPER, encoding="utf-8") as handle:
            tree = ast.parse(handle.read(), filename=HELPER)
        found = {}
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "LEG_CEILING_SECONDS":
                        if isinstance(node.value, ast.Constant) and isinstance(node.value.value, int):
                            found[target.id] = node.value.value
        self.assertEqual(
            found.get("LEG_CEILING_SECONDS"),
            EXPECTED_CEILING_SECONDS,
            f"scripts/verify-quint-model.py must define LEG_CEILING_SECONDS = {EXPECTED_CEILING_SECONDS}",
        )

    def test_justfile_exposes_check_quint_ceiling_recipe(self):
        with open(JUSTFILE, encoding="utf-8") as handle:
            text = handle.read()
        self.assertRegex(
            text,
            r"(?m)^check-quint-ceiling name start_file:\n\s+@?python -I -B scripts/verify-quint-model\.py ceiling \"\$1\" \"\$2\"$",
        )

    def test_boundary_1169_accepted_1170_and_1171_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            start_file = os.path.join(tmp, "quint-job-start")
            start_epoch = 1700000000
            write_text(start_file, f"{start_epoch}\n")

            for elapsed in (0, EXPECTED_CEILING_SECONDS - 1):
                res = run_helper(
                    "ceiling",
                    "pachinko_walk.pass-17of22",
                    start_file,
                    "--now",
                    str(start_epoch + elapsed),
                )
                self.assertEqual(res.returncode, 0, f"elapsed {elapsed} should pass: {res.stdout}")
                self.assertIn("pachinko_walk.pass-17of22", res.stdout)
                self.assertIn(f"{elapsed} s", res.stdout)
                self.assertIn(f"{EXPECTED_CEILING_SECONDS} s", res.stdout)

            for elapsed in (EXPECTED_CEILING_SECONDS, EXPECTED_CEILING_SECONDS + 1):
                res = run_helper(
                    "ceiling",
                    "pachinko_walk.pass-17of22",
                    start_file,
                    "--now",
                    str(start_epoch + elapsed),
                )
                self.assertEqual(res.returncode, 1, f"elapsed {elapsed} should fail: {res.stdout}")
                self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
                self.assertIn("pachinko_walk.pass-17of22", res.stdout)
                self.assertIn(f"{elapsed} s", res.stdout)
                self.assertIn(f"{EXPECTED_CEILING_SECONDS} s", res.stdout)

            join_ok = run_helper("ceiling", "quint", start_file, "--now", str(start_epoch + 51))
            self.assertEqual(join_ok.returncode, 0, join_ok.stdout)
            self.assertIn("quint", join_ok.stdout)
            self.assertIn("51 s", join_ok.stdout)
            self.assertIn(f"{EXPECTED_CEILING_SECONDS} s", join_ok.stdout)

    def test_refuses_missing_symlink_empty_malformed_and_future_start_time(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = os.path.join(tmp, "does-not-exist")
            res = run_helper("ceiling", "quint", missing, "--now", "1700000100")
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertNotIn("usage:", res.stdout)
            self.assertIn("cannot read", res.stdout)

            real_file = os.path.join(tmp, "real-start")
            write_text(real_file, "1700000000\n")
            link_file = os.path.join(tmp, "link-start")
            os.symlink(real_file, link_file)
            res = run_helper("ceiling", "quint", link_file, "--now", "1700000100")
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertIn("not a regular file", res.stdout)

            res = run_helper("ceiling", "quint", tmp, "--now", "1700000100")
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertIn("not a regular file", res.stdout)

            bad_contents = [
                "",
                "\n",
                "   \n",
                "abc\n",
                "0\n",
                "-10\n",
                "01700000000\n",
                "1700000000.5\n",
                "1700000000 1700000001\n",
                "1700000000\n1700000001\n",
                "1700000000\r\n",
                "1700000000\x00\n",
            ]
            for index, content in enumerate(bad_contents):
                bad_path = os.path.join(tmp, f"bad-{index}")
                write_text(bad_path, content)
                res = run_helper("ceiling", "quint", bad_path, "--now", "1700000100")
                self.assertEqual(res.returncode, 1, f"content {content!r} must be refused")
                self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
                self.assertNotIn("usage:", res.stdout)

            # Future start time (start > now)
            res = run_helper("ceiling", "quint", real_file, "--now", "1699999999")
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertIn("future", res.stdout)

            # Bad job/part name
            res = run_helper("ceiling", "bad name", real_file, "--now", "1700000100")
            self.assertEqual(res.returncode, 1)
            self.assertNotIn("usage:", res.stdout)

    def test_live_clock_without_now_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            now = int(time.time())
            ok_file = os.path.join(tmp, "ok")
            write_text(ok_file, f"{now}\n")
            res = run_helper("ceiling", "quint", ok_file)
            self.assertEqual(res.returncode, 0, res.stdout)

            over_file = os.path.join(tmp, "over")
            write_text(over_file, f"{now - EXPECTED_CEILING_SECONDS}\n")
            res = run_helper("ceiling", "quint", over_file)
            self.assertEqual(res.returncode, 1, res.stdout)
            self.assertIn("ceiling", res.stdout)

            future_file = os.path.join(tmp, "future")
            write_text(future_file, f"{now + 3600}\n")
            res = run_helper("ceiling", "quint", future_file)
            self.assertEqual(res.returncode, 1, res.stdout)
            self.assertIn("future", res.stdout)


class TestCiWorkflowCeilingWiring(unittest.TestCase):
    def test_ci_yml_wires_both_jobs_strictly(self):
        with open(CI_WORKFLOW, encoding="utf-8") as handle:
            text = handle.read()
        validate_ci_ceiling_wiring(text)
        parts = matrix_parts(text)
        self.assertTrue(parts, "no quint-part matrix entry found")
        line = f"          - {parts[0]}\n"
        for again in (line, f"          - '{parts[0]}'\n", f"          - {parts[0]} # again\n"):
            with self.subTest(again=again), self.assertRaises(AssertionError):
                matrix_parts(text.replace(line, line + again, 1))

    def test_check_job_fails_when_a_quint_job_fails(self):
        with open(CI_WORKFLOW, encoding="utf-8") as handle:
            good = handle.read()
        validate_check_aggregate(good)
        clause_first = "(needs.quint-part.result == 'success' && needs.quint.result == 'success')"
        mutants = [
            ("no always", good.replace("    if: always()\n", "", 1)),
            ("exit 0", good.replace("        run: exit 1\n", "        run: exit 0\n", 1)),
            ("needs no quint-part", good.replace("loadgen, quint-part, quint]", "loadgen, quint]", 1)),
            ("needs no quint", good.replace("loadgen, quint-part, quint]", "loadgen, quint-part]", 1)),
            ("negation dropped", good.replace("          !((needs.quint-part", "          ((needs.quint-part", 1)),
            (
                "skipped accepted",
                good.replace(clause_first, clause_first.replace("quint.result == 'success'", "quint.result != 'failure'"), 1),
            ),
            (
                "continue on error",
                good.replace("    timeout-minutes: 5\n    steps:", "    timeout-minutes: 5\n    continue-on-error: true\n    steps:", 1),
            ),
            ("second step", good + "      - run: true\n"),
        ]
        for label, bad in mutants:
            with self.subTest(mutant=label):
                self.assertNotEqual(bad, good)
                with self.assertRaises(AssertionError):
                    validate_check_aggregate(bad)

    def test_ci_wiring_validator_catches_regressions(self):
        good = """jobs:
  quint-part:
    name: quint-${{ matrix.part }}
    steps:
      - name: Record job start time
        run: date +%s > "$RUNNER_TEMP/quint-job-start"
      - uses: actions/checkout@abc
      - run: just verify-quint-part "$PART" "$RUNNER_TEMP"
        env:
          PART: ${{ matrix.part }}
      - run: just check-clean
      - uses: actions/upload-artifact@def
        with:
          name: quint-receipt-${{ matrix.part }}
          path: ${{ runner.temp }}/${{ matrix.part }}.receipt
          if-no-files-found: error
          retention-days: 7
          overwrite: true
      - name: Check job elapsed ceiling
        run: just check-quint-ceiling "$PART" "$RUNNER_TEMP/quint-job-start"
        env:
          PART: ${{ matrix.part }}
  quint:
    name: quint
    steps:
      - name: Record job start time
        run: date +%s > "$RUNNER_TEMP/quint-job-start"
      - uses: actions/checkout@abc
      - run: just verify-quint-join "$RUNNER_TEMP/quint-receipts"
      - run: just check-clean
      - name: Check job elapsed ceiling
        run: just check-quint-ceiling quint "$RUNNER_TEMP/quint-job-start"
"""
        validate_ci_ceiling_wiring(good)

        leg_run = 'run: just check-quint-ceiling "$PART" "$RUNNER_TEMP/quint-job-start"'
        join_run = 'run: just check-quint-ceiling quint "$RUNNER_TEMP/quint-job-start"'
        mutants = [
            ("leg ceiling || true", good.replace(leg_run, leg_run + " || true")),
            ("join ceiling echoed", good.replace(join_run, "run: echo '" + join_run[5:] + "'")),
            ("join || true", good.replace('quint-receipts"\n', 'quint-receipts" || true\n')),
            ("part || true", good.replace('"$PART" "$RUNNER_TEMP"\n', '"$PART" "$RUNNER_TEMP" || true\n')),
            ("start time refreshed in a block", good.replace(
                "      - name: Check job elapsed ceiling\n",
                "      - run: |\n"
                '          date +%s > "$RUNNER_TEMP/quint-job-start"\n'
                "      - name: Check job elapsed ceiling\n",
                1,
            )),
            ("start time refreshed", good.replace(
                "      - name: Check job elapsed ceiling\n",
                '      - run: date +%s > "$RUNNER_TEMP/quint-job-start"\n'
                "      - name: Check job elapsed ceiling\n",
                1,
            )),
            ("missing overwrite", good.replace("          overwrite: true\n", "")),
            ("if on start step", good.replace("      - name: Record job start time\n", "      - name: Record job start time\n        if: always()\n", 1)),
            ("continue-on-error on ceiling", good.replace("      - name: Check job elapsed ceiling\n", "      - name: Check job elapsed ceiling\n        continue-on-error: true\n", 1)),
            ("ceiling missing on quint", good.replace('      - name: Check job elapsed ceiling\n        run: just check-quint-ceiling quint "$RUNNER_TEMP/quint-job-start"\n', "")),
            ("start after checkout", good.replace(
                '      - name: Record job start time\n        run: date +%s > "$RUNNER_TEMP/quint-job-start"\n      - uses: actions/checkout@abc\n',
                '      - uses: actions/checkout@abc\n      - name: Record job start time\n        run: date +%s > "$RUNNER_TEMP/quint-job-start"\n',
                1,
            )),
            ("ceiling before upload", good.replace(
                '      - uses: actions/upload-artifact@def\n'
                '        with:\n'
                '          name: quint-receipt-${{ matrix.part }}\n'
                '          path: ${{ runner.temp }}/${{ matrix.part }}.receipt\n'
                '          if-no-files-found: error\n'
                '          retention-days: 7\n'
                '          overwrite: true\n'
                '      - name: Check job elapsed ceiling\n'
                '        run: just check-quint-ceiling "$PART" "$RUNNER_TEMP/quint-job-start"\n'
                '        env:\n'
                '          PART: ${{ matrix.part }}\n',
                '      - name: Check job elapsed ceiling\n'
                '        run: just check-quint-ceiling "$PART" "$RUNNER_TEMP/quint-job-start"\n'
                '        env:\n'
                '          PART: ${{ matrix.part }}\n'
                '      - uses: actions/upload-artifact@def\n'
                '        with:\n'
                '          name: quint-receipt-${{ matrix.part }}\n'
                '          path: ${{ runner.temp }}/${{ matrix.part }}.receipt\n'
                '          if-no-files-found: error\n'
                '          retention-days: 7\n'
                '          overwrite: true\n',
                1,
            )),
        ]
        for label, bad_yaml in mutants:
            with self.subTest(label=label):
                self.assertNotEqual(bad_yaml, good)
                with self.assertRaises(AssertionError):
                    validate_ci_ceiling_wiring(bad_yaml)


class TestCostCutAndPropertyCosts(unittest.TestCase):
    def test_cost_cut_deterministic_tie_breaking_and_source_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            costs_file = os.path.join(tmp, "costs.txt")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)

            # Source order: A, B, C, D, E, F
            # Costs: B=100, C=100 (tie -> B before C), A=50, D=40, E=40 (tie -> D before E), F=10
            # Dealing into 3 shards (lightest, tie -> lowest shard number):
            #   B(100) -> s1 (100)
            #   C(100) -> s2 (100)
            #   A(50)  -> s3 (50)
            #   D(40)  -> s3 (90)
            #   E(40)  -> s3 (130)
            #   F(10)  -> s1 (110)
            # In source order per shard:
            #   s1: [B, F]
            #   s2: [C]
            #   s3: [A, D, E]
            write_text(props_file, "A\nB\nC\nD\nE\nF\n")
            write_text(
                costs_file,
                "# comment\n\n"
                "property A 50\n"
                "property B 100\n"
                "property C 100\n"
                "property D 40\n"
                "property E 40\n"
                "property F 10\n"
                "mutant m-unrelated 999\n",
            )

            res = run_helper("cut", "--costs", costs_file, props_file, "3", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)

            shards = []
            for k in ("1", "2", "3"):
                with open(os.path.join(out_dir, k), encoding="utf-8") as handle:
                    shards.append(handle.read().splitlines())
            self.assertEqual(shards, [["B", "F"], ["C"], ["A", "D", "E"]])

            # partition stays independent of cut and validates the cost-cut shards
            part_ok = run_helper(
                "partition",
                props_file,
                os.path.join(out_dir, "1"),
                os.path.join(out_dir, "2"),
                os.path.join(out_dir, "3"),
            )
            self.assertEqual(part_ok.returncode, 0, part_ok.stdout)

    def test_unmeasured_property_counts_as_dearest_and_no_shard_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            costs_file = os.path.join(tmp, "costs.txt")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)

            # D is absent from costs_file -> counts as dearest (max = 100).
            # Tie with A(100) broken by source order -> A to s1, D to s2, B(20) to s3, C(10) to s3.
            write_text(props_file, "A\nB\nC\nD\n")
            write_text(costs_file, "property A 100\nproperty B 20\nproperty C 10\n")

            res = run_helper("cut", "--costs", costs_file, props_file, "3", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            shards = [read_lines(os.path.join(out_dir, str(k))) for k in (1, 2, 3)]
            self.assertEqual(shards, [["A"], ["D"], ["B", "C"]])

            # partition stays independent of cut and refuses a dropped or duplicated property
            dropped = os.path.join(tmp, "dropped-shard")
            write_text(dropped, "B\n")
            drop_res = run_helper(
                "partition",
                props_file,
                os.path.join(out_dir, "1"),
                os.path.join(out_dir, "2"),
                dropped,
            )
            self.assertEqual(drop_res.returncode, 1)
            self.assertIn("in no shard", drop_res.stdout)

            dup = os.path.join(tmp, "dup-shard")
            write_text(dup, "A\nB\nC\n")
            dup_res = run_helper(
                "partition",
                props_file,
                os.path.join(out_dir, "1"),
                os.path.join(out_dir, "2"),
                dup,
            )
            self.assertEqual(dup_res.returncode, 1)
            self.assertIn("in two shards", dup_res.stdout)

            # Extreme skew still leaves no shard empty
            out_skew = os.path.join(tmp, "cut-skew")
            os.mkdir(out_skew)
            skew_costs = os.path.join(tmp, "skew.txt")
            write_text(
                skew_costs,
                "property A 100000\nproperty B 1\nproperty C 1\nproperty D 1\n",
            )
            res_skew = run_helper("cut", "--costs", skew_costs, props_file, "4", out_skew)
            self.assertEqual(res_skew.returncode, 0, res_skew.stdout)
            for k in (1, 2, 3, 4):
                items = read_lines(os.path.join(out_skew, str(k)))
                self.assertEqual(len(items), 1)

    def test_mutant_cost_cut_ties_order_unmeasured_and_stale_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            slugs_file = os.path.join(tmp, "slugs")
            costs_file = os.path.join(tmp, "costs.txt")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)

            # Sorted slug order: m-a, m-b, m-c, m-d, m-e, m-f
            # Costs: m-b=100, m-c=100 (tie -> m-b before m-c), m-a=50,
            #        m-d=40, m-e=40 (tie -> m-d before m-e), m-f=10
            # Dealing into 3 shards (lightest, tie -> lowest shard number):
            #   m-b(100) -> s1 (100)
            #   m-c(100) -> s2 (100)
            #   m-a(50)  -> s3 (50)
            #   m-d(40)  -> s3 (90)
            #   m-e(40)  -> s3 (130)
            #   m-f(10)  -> s1 (110)
            # Written in sorted slug order per shard:
            #   s1: [m-b, m-f], s2: [m-c], s3: [m-a, m-d, m-e]
            write_text(slugs_file, "m-a\nm-b\nm-c\nm-d\nm-e\nm-f\n")
            write_text(
                costs_file,
                "# comment\n\n"
                "property Alpha 10\n"
                "mutant m-a 50\n"
                "mutant m-b 100\n"
                "mutant m-c 100\n"
                "mutant m-d 40\n"
                "mutant m-e 40\n"
                "mutant m-f 10\n",
            )
            res = run_helper("cut", "--slugs", "--costs", costs_file, slugs_file, "3", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            shards = [read_lines(os.path.join(out_dir, str(k))) for k in (1, 2, 3)]
            self.assertEqual(shards, [["m-b", "m-f"], ["m-c"], ["m-a", "m-d", "m-e"]])

            # partition --slugs stays independent and validates the cost-cut shards
            part_ok = run_helper(
                "partition",
                "--slugs",
                slugs_file,
                os.path.join(out_dir, "1"),
                os.path.join(out_dir, "2"),
                os.path.join(out_dir, "3"),
            )
            self.assertEqual(part_ok.returncode, 0, part_ok.stdout)

            # Equal costs follow input (sorted slug) order, and within one shard too.
            eq_slugs = os.path.join(tmp, "eq-slugs")
            eq_costs = os.path.join(tmp, "eq-costs.txt")
            write_text(eq_slugs, "m-z\nm-a\n")
            write_text(eq_costs, "mutant m-a 10\nmutant m-z 10\n")
            eq_out2 = os.path.join(tmp, "eq-out2")
            os.mkdir(eq_out2)
            self.assertEqual(
                run_helper("cut", "--slugs", "--costs", eq_costs, eq_slugs, "2", eq_out2).returncode,
                0,
            )
            self.assertEqual(read_lines(os.path.join(eq_out2, "1")), ["m-z"])
            self.assertEqual(read_lines(os.path.join(eq_out2, "2")), ["m-a"])
            eq_out1 = os.path.join(tmp, "eq-out1")
            os.mkdir(eq_out1)
            self.assertEqual(
                run_helper("cut", "--slugs", "--costs", eq_costs, eq_slugs, "1", eq_out1).returncode,
                0,
            )
            self.assertEqual(read_lines(os.path.join(eq_out1, "1")), ["m-z", "m-a"])

            # Unmeasured slug counts as dearest mutant row of THAT instance (not another instance).
            # Instance slugs: m-a(20), m-b(10), m-c(10), m-d(unmeasured -> 20, NOT m-other's 500).
            # With default=20 across 2 shards:
            #   m-a(20) -> s1 (20)
            #   m-d(20) -> s2 (20)
            #   m-b(10) -> s1 (30)
            #   m-c(10) -> s2 (30)
            # (If m-d wrongly used 500 from m-other, m-d would get 500 alone in s1 and
            #  m-a, m-b, m-c would all pile into s2!)
            inst_slugs = os.path.join(tmp, "inst-slugs")
            all_slugs = os.path.join(tmp, "all-slugs")
            multi_costs = os.path.join(tmp, "multi-costs.txt")
            write_text(inst_slugs, "m-a\nm-b\nm-c\nm-d\n")
            write_text(all_slugs, "m-a\nm-b\nm-c\nm-d\nm-other\n")
            write_text(
                multi_costs,
                "property Alpha 10\n"
                "mutant m-a 20\n"
                "mutant m-b 10\n"
                "mutant m-c 10\n"
                "mutant m-other 500\n",
            )
            multi_out = os.path.join(tmp, "multi-out")
            os.mkdir(multi_out)
            res_multi = run_helper(
                "cut",
                "--slugs",
                "--costs",
                multi_costs,
                "--all-slugs",
                all_slugs,
                inst_slugs,
                "2",
                multi_out,
            )
            self.assertEqual(res_multi.returncode, 0, res_multi.stdout)
            self.assertEqual(read_lines(os.path.join(multi_out, "1")), ["m-a", "m-b"])
            self.assertEqual(read_lines(os.path.join(multi_out, "2")), ["m-c", "m-d"])

            # Instance with zero measured mutant rows still cuts cleanly (all equal weight)
            zero_costs = os.path.join(tmp, "zero-mutant-costs.txt")
            write_text(zero_costs, "property Alpha 10\nmutant m-other 500\n")
            zero_out = os.path.join(tmp, "zero-out")
            os.mkdir(zero_out)
            res_zero = run_helper(
                "cut",
                "--slugs",
                "--costs",
                zero_costs,
                "--all-slugs",
                all_slugs,
                inst_slugs,
                "2",
                zero_out,
            )
            self.assertEqual(res_zero.returncode, 0, res_zero.stdout)
            self.assertEqual(read_lines(os.path.join(zero_out, "1")), ["m-a", "m-c"])
            self.assertEqual(read_lines(os.path.join(zero_out, "2")), ["m-b", "m-d"])

            # Stale mutant row naming no patch in slugs / --all-slugs is refused, by
            # whole slug: `m` (as if m.patch were renamed m-a.patch) is a prefix of
            # every real slug, and is refused like the unrelated `m-deleted`.
            for stale in ("m-deleted", "m"):
                stale_costs = os.path.join(tmp, f"stale-mutant-costs-{stale}.txt")
                write_text(stale_costs, f"property Alpha 10\nmutant m-a 20\nmutant {stale} 15\n")
                for label, extra in (("slugs", ()), ("all-slugs", ("--all-slugs", all_slugs))):
                    stale_out = os.path.join(tmp, f"stale-out-{stale}-{label}")
                    os.mkdir(stale_out)
                    bad_stale = run_helper(
                        "cut", "--slugs", "--costs", stale_costs, *extra, inst_slugs, "2", stale_out
                    )
                    self.assertEqual(bad_stale.returncode, 1, f"{stale} with {label}")
                    self.assertNotIn("usage:", bad_stale.stdout)
                    self.assertIn(f"{stale} (in {stale_costs} line 3)", bad_stale.stdout)
                    self.assertIn("not a mutant patch", bad_stale.stdout)

    def test_cost_file_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            write_text(props_file, "A\nB\nC\n")

            def attempt(costs_path):
                out_dir = tempfile.mkdtemp(dir=tmp)
                return run_helper("cut", "--costs", costs_path, props_file, "2", out_dir)

            # Missing file
            res = attempt(os.path.join(tmp, "missing.txt"))
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertNotIn("usage:", res.stdout)
            self.assertIn("cannot read", res.stdout)

            # Symlink
            good_costs = os.path.join(tmp, "good.txt")
            write_text(good_costs, "property A 10\nproperty B 20\nproperty C 30\n")
            link_costs = os.path.join(tmp, "link.txt")
            os.symlink(good_costs, link_costs)
            res = attempt(link_costs)
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertIn("not a regular file", res.stdout)

            # Malformed, old 2-field format, unknown kind, non-positive, duplicate, unknown property, empty, CR, NUL
            bad_cases = [
                ("empty", "", "empty"),
                ("comments-only", "# nothing here\n\n", "no cost"),
                ("old-two-field", "A 10\n", "line 1"),
                ("unknown-kind", "witness A 10\n", "line 1"),
                ("bad-mutant-slug", "property A 10\nmutant BadSlug 10\n", "line 2"),
                ("bad-property-name", "property bad-name 10\n", "line 1"),
                ("no-cost", "property A\n", "line 1"),
                ("extra-field", "property A 10 20\n", "line 1"),
                ("equals-syntax", "property A=10\n", "line 1"),
                ("tab-sep", "property\tA\t10\n", "line 1"),
                ("double-space", "property  A 10\n", "line 1"),
                ("leading-space", " property A 10\n", "line 1"),
                ("trailing-space", "property A 10 \n", "line 1"),
                ("zero-cost", "property A 0\n", "line 1"),
                ("negative-cost", "property A -5\n", "line 1"),
                ("leading-zero-cost", "property A 010\n", "line 1"),
                ("float-cost", "property A 10.5\n", "line 1"),
                ("alpha-cost", "property A ten\n", "line 1"),
                ("duplicate-property", "property A 10\nproperty A 20\n", "twice"),
                ("duplicate-mutant", "property A 10\nmutant m-1 10\nmutant m-1 20\n", "twice"),
                ("unknown-property", "property A 10\nproperty NotAProperty 20\n", "not a property"),
                ("canary", "property A 10\nproperty Canary 20\n", "not a property"),
                ("only-mutant-rows", "mutant m-1 10\n", "no property cost"),
                ("carriage-return", "property A 10\r\n", "carriage return"),
                ("nul-byte", "property A 10\x00\n", "NUL byte"),
            ]
            for label, content, want in bad_cases:
                with self.subTest(label=label):
                    bad_path = os.path.join(tmp, f"bad-{label}.txt")
                    write_text(bad_path, content)
                    res = attempt(bad_path)
                    self.assertEqual(res.returncode, 1, f"{label} must be refused")
                    self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
                    self.assertNotIn("usage:", res.stdout)
                    self.assertIn(want, res.stdout)

    def test_equal_costs_follow_source_order_not_the_alphabet(self):
        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            costs_file = os.path.join(tmp, "costs.txt")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)
            write_text(props_file, "Z\nA\n")
            write_text(costs_file, "property A 10\nproperty Z 10\n")
            res = run_helper("cut", "--costs", costs_file, props_file, "2", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertEqual(read_lines(os.path.join(out_dir, "1")), ["Z"])
            self.assertEqual(read_lines(os.path.join(out_dir, "2")), ["A"])

            # Within one shard too, whatever the costs.
            one_dir = os.path.join(tmp, "one")
            os.mkdir(one_dir)
            res = run_helper("cut", "--costs", costs_file, props_file, "1", one_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            self.assertEqual(read_lines(os.path.join(one_dir, "1")), ["Z", "A"])

    def test_cost_cut_counts_whole_weights_and_breaks_ties_by_shard_alone(self):
        # Each case: (names, costs, shards, expected cut), run as property names and
        # as mutant slugs. A 300 s item outweighs three of 100 s, so a weight capped
        # at 100 would deal [A, C] and [B, D]. Dealing 5, 4, 3, 1, 1, 1 into two
        # shards leaves both at 7 before the last item, which goes to the lowest
        # shard (decision 0031) even though that shard holds more items.
        cases = (
            (["A", "B", "C", "D"], [300, 100, 100, 100], 2, [["A"], ["B", "C", "D"]]),
            (
                ["U", "V", "W", "X", "Y", "Z"],
                [5, 4, 3, 1, 1, 1],
                2,
                [["U", "X", "Y", "Z"], ["V", "W"]],
            ),
        )
        with tempfile.TemporaryDirectory() as tmp:
            for idx, (names, costs, shards, expected) in enumerate(cases):
                for kind in ("property", "mutant"):
                    if kind == "mutant":
                        items = ["m-" + name.lower() for name in names]
                        want = [["m-" + name.lower() for name in shard] for shard in expected]
                        flags = ("--slugs",)
                    else:
                        items, want, flags = names, expected, ()
                    case_dir = os.path.join(tmp, f"{idx}-{kind}")
                    out_dir = os.path.join(case_dir, "cut")
                    os.makedirs(out_dir)
                    items_file = os.path.join(case_dir, "items")
                    costs_file = os.path.join(case_dir, "costs.txt")
                    write_text(items_file, "\n".join(items) + "\n")
                    write_text(
                        costs_file,
                        "".join(f"{kind} {item} {cost}\n" for item, cost in zip(items, costs)),
                    )
                    res = run_helper(
                        "cut", *flags, "--costs", costs_file, items_file, str(shards), out_dir
                    )
                    self.assertEqual(res.returncode, 0, res.stdout)
                    got = [read_lines(os.path.join(out_dir, str(k))) for k in range(1, shards + 1)]
                    self.assertEqual(got, want, f"case {idx}, {kind}")

    def test_real_property_costs_table_cuts_the_real_model(self):
        # No count, cost or sum is pinned: decision 0031 lets a property stay
        # unmeasured, and a re-timed row is not a defect. `cut` itself refuses a
        # row that names no property of the model. The properties and each
        # instance's pass-shards are read as the runner reads them: Quint's parse
        # and the helper's `lists`, and at most one `pass-shards` line, else 1.
        instances, props = read_model_lists(MODEL_QNT)
        self.assertGreater(len(instances), 0)
        self.assertGreater(len(props), 0)
        with open(BOUNDS, encoding="utf-8") as handle:
            bounds_text = handle.read()

        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            write_text(props_file, "\n".join(props) + "\n")
            for inst in instances:
                found = re.findall(
                    rf"(?m)^{re.escape(inst)} pass-shards=([1-9][0-9]*)$", bounds_text
                )
                self.assertLessEqual(len(found), 1, inst)
                count = int(found[0]) if found else 1
                out_dir = os.path.join(tmp, inst + ".cut")
                os.mkdir(out_dir)

                res = run_helper("cut", "--costs", COSTS_FILE, props_file, str(count), out_dir)
                self.assertEqual(res.returncode, 0, res.stdout)

                shard_paths = [os.path.join(out_dir, str(k)) for k in range(1, count + 1)]
                part_res = run_helper("partition", props_file, *shard_paths)
                self.assertEqual(part_res.returncode, 0, part_res.stdout)

    def test_model_lists_read_annotated_and_skip_local_vals(self):
        # An annotated property is a property; a local `val` and a commented one
        # are not, as Quint's parse and the helper's `lists` read them.
        with tempfile.TemporaryDirectory() as tmp:
            model = os.path.join(tmp, "pachinko.qnt")
            with open(MODEL_QNT, encoding="utf-8") as handle:
                text = handle.read()
            # Insert before the line that closes `module pachinko {`: the first line
            # after it that is exactly `}`.
            lines = text.split("\n")
            self.assertEqual(lines.count("module pachinko {"), 1)
            closing = lines.index("}", lines.index("module pachinko {"))
            lines[closing:closing] = [
                "  val AnnotatedProperty: bool = true",
                "  pure def localHelper(n: int): bool = {",
                "    val LocalOnly = n > 0",
                "    LocalOnly",
                "  }",
                "  /*",
                "  val CommentedOut = true",
                "  */",
            ]
            write_text(model, "\n".join(lines))
            _instances, base_props = read_model_lists(MODEL_QNT)
            _instances, props = read_model_lists(model)
            self.assertEqual(props, base_props + ["AnnotatedProperty"])

    def test_mutant_cost_cut_puts_a_dominant_mutant_alone(self):
        # A fixed roster in the shape of the 98acde5 table: one mutant dearer than the
        # rest over (shards - 1) sits alone, and the others are dealt by cost.
        with tempfile.TemporaryDirectory() as tmp:
            slugs_file = os.path.join(tmp, "slugs")
            costs_file = os.path.join(tmp, "costs.txt")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_text(slugs_file, "m-a\nm-b\nm-big\nm-c\nm-d\nm-e\nm-f\n")
            write_text(
                costs_file,
                "mutant m-a 20\nmutant m-b 18\nmutant m-big 339\nmutant m-c 15\n"
                "mutant m-d 14\nmutant m-e 12\nmutant m-f 11\n",
            )
            res = run_helper(
                "cut", "--slugs", "--costs", costs_file, "--all-slugs", slugs_file,
                slugs_file, "4", out_dir,
            )
            self.assertEqual(res.returncode, 0, res.stdout)
            shards = [read_lines(os.path.join(out_dir, str(k))) for k in range(1, 5)]
            self.assertEqual(shards, [["m-big"], ["m-a", "m-f"], ["m-b", "m-e"], ["m-c", "m-d"]])

    def test_real_costs_table_cuts_the_real_mutants(self):
        # As prepare_mutant_shards does: each instance's patches, by their
        # `# instance:` header, cut with --all-slugs over every patch. No cost, count
        # or slug is pinned, since an unmeasured mutant is valid (decision 0031). When
        # the table measures every slug of an instance and its dearest row is at least
        # the sum of the others over (shards - 1), that mutant sits alone, as
        # qm23-release-frees-other-leases did at 98acde5.
        all_slugs = sorted(
            name[:-6]
            for name in os.listdir(MUTANTS_DIR)
            if name.endswith(".patch") and os.path.isfile(os.path.join(MUTANTS_DIR, name))
        )
        self.assertGreater(len(all_slugs), 0)
        by_instance = {}
        for slug in all_slugs:
            # As read_mutant_headers reads it: the header is every line before the
            # first `--- ` line.
            insts = []
            with open(os.path.join(MUTANTS_DIR, slug + ".patch"), encoding="utf-8") as handle:
                for line in handle.read().split("\n"):
                    if line.startswith("--- "):
                        break
                    if line.startswith("# instance: "):
                        insts.append(line[len("# instance: "):])
            self.assertEqual(len(insts), 1, slug)
            by_instance.setdefault(insts[0], []).append(slug)
        with open(BOUNDS, encoding="utf-8") as handle:
            bounds_text = handle.read()
        with open(COSTS_FILE, encoding="utf-8") as handle:
            rows = {
                m.group(1): int(m.group(2))
                for m in re.finditer(r"(?m)^mutant (\S+) ([1-9][0-9]*)$", handle.read())
            }

        with tempfile.TemporaryDirectory() as tmp:
            all_file = os.path.join(tmp, "mutants.list")
            write_text(all_file, "\n".join(all_slugs) + "\n")
            for inst, slugs in sorted(by_instance.items()):
                found = re.findall(
                    rf"(?m)^{re.escape(inst)} mutant-shards=([1-9][0-9]*)$", bounds_text
                )
                self.assertLessEqual(len(found), 1, inst)
                count = int(found[0]) if found else 1
                slugs_file = os.path.join(tmp, inst)
                out_dir = os.path.join(tmp, inst + ".cut")
                os.mkdir(out_dir)
                write_text(slugs_file, "\n".join(slugs) + "\n")
                res = run_helper(
                    "cut", "--slugs", "--costs", COSTS_FILE, "--all-slugs", all_file,
                    slugs_file, str(count), out_dir,
                )
                self.assertEqual(res.returncode, 0, res.stdout)
                shard_paths = [os.path.join(out_dir, str(k)) for k in range(1, count + 1)]
                part_res = run_helper("partition", "--slugs", slugs_file, *shard_paths)
                self.assertEqual(part_res.returncode, 0, part_res.stdout)

                if count > 1 and all(slug in rows for slug in slugs):
                    dearest = max(slugs, key=lambda slug: rows[slug])  # the first of equals
                    rest = sum(rows[slug] for slug in slugs) - rows[dearest]
                    if (count - 1) * rows[dearest] >= rest:
                        shards = [read_lines(path) for path in shard_paths]
                        self.assertIn([dearest], shards, inst)


class TestReceiptCostsDigestAndJoin(unittest.TestCase):
    def _build_join_fixture(self, tmp):
        model = os.path.join(tmp, "pachinko.qnt")
        bounds = os.path.join(tmp, "verify.txt")
        costs = os.path.join(tmp, "costs.txt")
        runner = os.path.join(tmp, "runner.sh")
        helper = os.path.join(tmp, "helper.py")
        write_text(model, "model\n")
        write_text(
            bounds,
            "pachinko_walk max-steps=5\n"
            "pachinko_walk pass-shards=2\n"
            "pachinko_walk mutant-shards=2\n",
        )
        write_text(
            costs,
            "property A 10\n"
            "property B 100\n"
            "property C 90\n"
            "property D 20\n"
            "mutant m-a 10\n"
            "mutant m-b 100\n"
            "mutant m-c 90\n"
            "mutant m-d 20\n",
        )
        write_text(runner, "runner\n")
        write_text(helper, "helper\n")

        digests = os.path.join(tmp, "digests")
        res = run_helper(
            "digests",
            digests,
            "model",
            model,
            "bounds",
            bounds,
            "costs",
            costs,
            "runner",
            runner,
            "helper",
            helper,
        )
        self.assertEqual(res.returncode, 0, res.stdout)

        props_file = os.path.join(tmp, "properties")
        witnesses_file = os.path.join(tmp, "witnesses")
        bounds_file = os.path.join(tmp, "bounds")
        shards_file = os.path.join(tmp, "shards")
        m_shards_file = os.path.join(tmp, "mutant-shards")
        mutants_file = os.path.join(tmp, "mutants.expected")
        write_text(props_file, "A\nB\nC\nD\n")
        write_text(witnesses_file, "witness_R\n")
        write_text(bounds_file, "pachinko_walk 5\n")
        write_text(shards_file, "pachinko_walk 2\n")
        write_text(m_shards_file, "pachinko_walk 2\n")

        m_dir = os.path.join(tmp, "mutants")
        os.mkdir(m_dir)
        slugs = ["m-a", "m-b", "m-c", "m-d"]
        for slug in slugs:
            write_text(os.path.join(m_dir, f"{slug}.patch"), f"patch {slug}\n")
        slugs_file = os.path.join(tmp, "slugs")
        write_text(slugs_file, "\n".join(slugs) + "\n")
        pdigests = os.path.join(tmp, "patch.digests")
        self.assertEqual(run_helper("patch-digests", m_dir, slugs_file, pdigests).returncode, 0)
        sha_by_slug = dict(line.split(" ") for line in read_lines(pdigests))
        write_text(
            mutants_file,
            "".join(f"{slug} pachinko_walk A {sha_by_slug[slug]}\n" for slug in slugs),
        )

        cut_dir = os.path.join(tmp, "cut")
        os.makedirs(os.path.join(cut_dir, "pachinko_walk"))
        res_cut = run_helper(
            "cut", "--costs", costs, props_file, "2", os.path.join(cut_dir, "pachinko_walk")
        )
        self.assertEqual(res_cut.returncode, 0, res_cut.stdout)

        m_cut_dir = os.path.join(tmp, "mutant-cut")
        os.makedirs(os.path.join(m_cut_dir, "pachinko_walk"))
        res_mcut = run_helper(
            "cut",
            "--slugs",
            "--costs",
            costs,
            slugs_file,
            "2",
            os.path.join(m_cut_dir, "pachinko_walk"),
        )
        self.assertEqual(res_mcut.returncode, 0, res_mcut.stdout)

        # Cost cut of A(10), B(100), C(90), D(20) into 2 shards:
        #   B(100) -> s1 (100), C(90) -> s2 (90), D(20) -> s2 (110), A(10) -> s1 (110)
        # Source order: s1=[A, B], s2=[C, D] (and same for m-a..m-d)
        s1 = read_lines(os.path.join(cut_dir, "pachinko_walk", "1"))
        s2 = read_lines(os.path.join(cut_dir, "pachinko_walk", "2"))
        self.assertEqual((s1, s2), (["A", "B"], ["C", "D"]))
        ms1 = read_lines(os.path.join(m_cut_dir, "pachinko_walk", "1"))
        ms2 = read_lines(os.path.join(m_cut_dir, "pachinko_walk", "2"))
        self.assertEqual((ms1, ms2), (["m-a", "m-b"], ["m-c", "m-d"]))

        receipts_dir = os.path.join(tmp, "receipts")
        os.mkdir(receipts_dir)
        bodies = {
            "pachinko_walk.pass-1of2.receipt": (
                "part pachinko_walk.pass-1of2\n"
                "canary pachinko_walk 5 5\n"
                "pass pachinko_walk 5 A B\n"
            ),
            "pachinko_walk.pass-2of2.receipt": (
                "part pachinko_walk.pass-2of2\n"
                "canary pachinko_walk 5 5\n"
                "pass pachinko_walk 5 C D\n"
            ),
            "pachinko_walk.witnesses.receipt": (
                "part pachinko_walk.witnesses\n"
                "witness pachinko_walk 5 witness_R\n"
            ),
            "pachinko_walk.mutants-1of2.receipt": (
                "part pachinko_walk.mutants-1of2\n"
                f"mutant m-a pachinko_walk 5 A {sha_by_slug['m-a']}\n"
                f"mutant m-b pachinko_walk 5 A {sha_by_slug['m-b']}\n"
            ),
            "pachinko_walk.mutants-2of2.receipt": (
                "part pachinko_walk.mutants-2of2\n"
                f"mutant m-c pachinko_walk 5 A {sha_by_slug['m-c']}\n"
                f"mutant m-d pachinko_walk 5 A {sha_by_slug['m-d']}\n"
            ),
        }
        for filename, body in bodies.items():
            body_path = os.path.join(tmp, filename + ".body")
            write_text(body_path, body)
            wr = run_helper("write-receipt", os.path.join(receipts_dir, filename), digests, body_path, "12")
            self.assertEqual(wr.returncode, 0, wr.stdout)

        return {
            "costs": costs,
            "digests": digests,
            "bounds_file": bounds_file,
            "shards_file": shards_file,
            "cut_dir": cut_dir,
            "m_shards_file": m_shards_file,
            "m_cut_dir": m_cut_dir,
            "props_file": props_file,
            "witnesses_file": witnesses_file,
            "mutants_file": mutants_file,
            "receipts_dir": receipts_dir,
            "model": model,
            "bounds": bounds,
            "runner": runner,
            "helper": helper,
        }

    def test_receipt_version_2_costs_digest_and_join_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            fx = self._build_join_fixture(tmp)
            first_receipt = read_lines(
                os.path.join(fx["receipts_dir"], "pachinko_walk.pass-1of2.receipt")
            )
            self.assertEqual(first_receipt[0], "verify-quint-receipt 2")
            self.assertTrue(first_receipt[1].startswith("model "))
            self.assertTrue(first_receipt[2].startswith("bounds "))
            self.assertTrue(first_receipt[3].startswith("costs "))
            self.assertTrue(first_receipt[4].startswith("runner "))
            self.assertTrue(first_receipt[5].startswith("helper "))

            join_out = os.path.join(tmp, "join.out")
            ok = run_helper(
                "join",
                "--costs",
                fx["costs"],
                fx["receipts_dir"],
                "quint",
                fx["digests"],
                fx["bounds_file"],
                fx["shards_file"],
                fx["cut_dir"],
                fx["m_shards_file"],
                fx["m_cut_dir"],
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                join_out,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout)

            # Receipt made under another cost table is refused by costs digest
            other_costs = os.path.join(tmp, "other-costs.txt")
            write_text(
                other_costs,
                "property A 10\n"
                "property B 101\n"
                "property C 90\n"
                "property D 20\n"
                "mutant m-a 10\n"
                "mutant m-b 100\n"
                "mutant m-c 90\n"
                "mutant m-d 20\n",
            )
            other_digests = os.path.join(tmp, "other-digests")
            self.assertEqual(
                run_helper(
                    "digests",
                    other_digests,
                    "model",
                    fx["model"],
                    "bounds",
                    fx["bounds"],
                    "costs",
                    other_costs,
                    "runner",
                    fx["runner"],
                    "helper",
                    fx["helper"],
                ).returncode,
                0,
            )
            bad_cost = run_helper(
                "join",
                "--costs",
                other_costs,
                fx["receipts_dir"],
                "quint",
                other_digests,
                fx["bounds_file"],
                fx["shards_file"],
                fx["cut_dir"],
                fx["m_shards_file"],
                fx["m_cut_dir"],
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                os.path.join(tmp, "join-bad-cost.out"),
            )
            self.assertEqual(bad_cost.returncode, 1)
            self.assertIn("costs digest", bad_cost.stdout)

            # Tampered pass cut_dir (positional instead of cost-cut) is refused by join --costs
            tampered_cut = os.path.join(tmp, "tampered-cut")
            os.makedirs(os.path.join(tampered_cut, "pachinko_walk"))
            write_text(os.path.join(tampered_cut, "pachinko_walk", "1"), "A\nC\n")
            write_text(os.path.join(tampered_cut, "pachinko_walk", "2"), "B\nD\n")
            bad_cut = run_helper(
                "join",
                "--costs",
                fx["costs"],
                fx["receipts_dir"],
                "quint",
                fx["digests"],
                fx["bounds_file"],
                fx["shards_file"],
                tampered_cut,
                fx["m_shards_file"],
                fx["m_cut_dir"],
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                os.path.join(tmp, "join-bad-cut.out"),
            )
            self.assertEqual(bad_cut.returncode, 1)
            self.assertIn("cost cut", bad_cut.stdout)

            # Tampered mutant_cut_dir (positional instead of cost-cut) is refused by join --costs
            tampered_mcut = os.path.join(tmp, "tampered-mcut")
            os.makedirs(os.path.join(tampered_mcut, "pachinko_walk"))
            write_text(os.path.join(tampered_mcut, "pachinko_walk", "1"), "m-a\nm-c\n")
            write_text(os.path.join(tampered_mcut, "pachinko_walk", "2"), "m-b\nm-d\n")
            bad_mcut = run_helper(
                "join",
                "--costs",
                fx["costs"],
                fx["receipts_dir"],
                "quint",
                fx["digests"],
                fx["bounds_file"],
                fx["shards_file"],
                fx["cut_dir"],
                fx["m_shards_file"],
                tampered_mcut,
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                os.path.join(tmp, "join-bad-mcut.out"),
            )
            self.assertEqual(bad_mcut.returncode, 1)
            self.assertNotIn("usage:", bad_mcut.stdout)
            self.assertIn("cost cut", bad_mcut.stdout)

            # Stale mutant row in costs.txt is refused by join --costs, by whole slug:
            # `m` is a prefix of every real slug, and is refused like `m-ghost`. The
            # real rows stay, so the stale row is the only fault.
            for stale in ("m-ghost", "m"):
                stale_costs = os.path.join(tmp, f"stale-join-costs-{stale}.txt")
                write_text(
                    stale_costs,
                    "property A 10\n"
                    "property B 100\n"
                    "property C 90\n"
                    "property D 20\n"
                    "mutant m-a 10\n"
                    "mutant m-b 100\n"
                    "mutant m-c 90\n"
                    "mutant m-d 20\n"
                    f"mutant {stale} 50\n",
                )
                bad_stale = run_helper(
                    "join",
                    "--costs",
                    stale_costs,
                    fx["receipts_dir"],
                    "quint",
                    fx["digests"],
                    fx["bounds_file"],
                    fx["shards_file"],
                    fx["cut_dir"],
                    fx["m_shards_file"],
                    fx["m_cut_dir"],
                    fx["props_file"],
                    fx["witnesses_file"],
                    fx["mutants_file"],
                    os.path.join(tmp, f"join-bad-stale-{stale}.out"),
                )
                self.assertEqual(bad_stale.returncode, 1, stale)
                self.assertNotIn("usage:", bad_stale.stdout)
                self.assertIn(f"{stale} (in {stale_costs} line 9)", bad_stale.stdout)
                self.assertIn("not a mutant patch", bad_stale.stdout)

            # Version-1 receipt (no costs digest line) is refused
            v1_path = os.path.join(fx["receipts_dir"], "pachinko_walk.witnesses.receipt")
            v1_lines = read_lines(v1_path)
            v1_lines = ["verify-quint-receipt 1"] + [
                line for line in v1_lines[1:] if not line.startswith("costs ")
            ]
            write_text(v1_path, "\n".join(v1_lines) + "\n")
            bad_v1 = run_helper(
                "join",
                "--costs",
                fx["costs"],
                fx["receipts_dir"],
                "quint",
                fx["digests"],
                fx["bounds_file"],
                fx["shards_file"],
                fx["cut_dir"],
                fx["m_shards_file"],
                fx["m_cut_dir"],
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                os.path.join(tmp, "join-bad-v1.out"),
            )
            self.assertEqual(bad_v1.returncode, 1)
            self.assertIn("verify-quint-receipt 2", bad_v1.stdout)

            # Bare `join` without `--costs` is refused (decision 0031 / QM23 merge)
            bad_bare = run_helper(
                "join",
                fx["receipts_dir"],
                "quint",
                fx["digests"],
                fx["bounds_file"],
                fx["shards_file"],
                fx["cut_dir"],
                fx["m_shards_file"],
                fx["m_cut_dir"],
                fx["props_file"],
                fx["witnesses_file"],
                fx["mutants_file"],
                os.path.join(tmp, "join-bare.out"),
            )
            self.assertEqual(bad_bare.returncode, 1)
            self.assertIn("usage:", bad_bare.stdout)


class TestGate21CheckQuintDiscovery(unittest.TestCase):
    def test_check_quint_runs_test_verify_quint_glob_and_requires_ceiling_test(self):
        with open(CHECK_QUINT, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("test_verify_quint*.py", text)
        self.assertIn("scripts/tests/test_verify_quint_ceiling.py", text)
        self.assertIn("scripts/tests/test_verify_quint_ceiling.py is missing", text)
        self.assertIn("scripts/tests/test_verify_quint_model.py", text)
        self.assertIn("scripts/tests/test_verify_quint_model.py is missing", text)
        self.assertIn("yielded no test", text)
        self.assertIn('TMPDIR="${TMPDIR:-/tmp}" python -I -B -c', text)

    def test_runner_wires_costs_into_cut_digests_and_join(self):
        with open(RUNNER, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("costs=$dir/costs.txt", text)
        self.assertIn('cut --costs "$costs"', text)
        self.assertIn(
            'cut --slugs --costs "$costs" --all-slugs "$tmp/mutants.list" "$tmp/mutant-lists/$pms_inst"',
            text,
        )
        self.assertIn('join --costs "$costs"', text)
        self.assertIn('costs "$costs"', text)
        self.assertIn(
            'check-digests "$tmp/digests" model "$model" bounds "$bounds" costs "$costs" runner "$runner" helper "$helper"',
            text,
        )


class TestStepReleaseFirstPin(unittest.TestCase):
    @staticmethod
    def _name(name):
        return {"id": 1, "kind": "name", "name": name}

    @staticmethod
    def _app(opcode, *args):
        return {"id": 1, "kind": "app", "opcode": opcode, "args": list(args)}

    @staticmethod
    def _let(name, qualifier, rhs, body):
        return {
            "id": 1,
            "kind": "let",
            "opdef": {
                "id": 1,
                "kind": "def",
                "name": name,
                "qualifier": qualifier,
                "expr": rhs,
            },
            "expr": body,
        }

    def _arm(self, action_op):
        return self._app(
            "actionAll",
            self._app(action_op, self._name("consumer"), self._name("lease")),
            self._app("assign", self._name("last"), self._name("step_val")),
            self._app("assign", self._name("prev"), self._name("state")),
        )

    def _model(self, step_expr, *, qualifier="action", include_step=True, extra_decls=None):
        decls = list(extra_decls or [])
        if include_step:
            decls.append(
                {
                    "id": 10,
                    "kind": "def",
                    "name": "step",
                    "qualifier": qualifier,
                    "expr": step_expr,
                }
            )
        return {
            "stage": "parsing",
            "modules": [{"id": 1, "name": "pachinko", "declarations": decls}],
        }

    def _step_with_arms(self, arms):
        body = self._app(
            "actionAll",
            self._app("assign", self._name("validNames"), self._name("validNames")),
            self._app("actionAny", *arms),
        )
        return self._let(
            "consumer",
            "nondet",
            self._app("oneOf", self._name("consumerIds")),
            self._let("lease", "val", {"id": 1, "kind": "int", "value": 1}, body),
        )

    def test_live_model_step_puts_release_first(self):
        # Gate 21 pin (decision 0031, T81): the first arm of `any` in `action step`
        # of module `pachinko` must directly call `release`. Read from `just quint
        # parse` JSON, never from source text, and pin only arm 0 so later tickets
        # can append actions freely.
        data = read_model_json(MODEL_QNT)
        validate_step_release_first(data)

        # Controls on the live parsed JSON: moving arm 0 to the end (old order)
        # must be refused; swapping two later arms must still pass.
        old_order = copy.deepcopy(data)
        old_any = _find_step_dispatch_any(old_order)
        self.assertGreaterEqual(len(old_any["args"]), 3)
        old_any["args"] = old_any["args"][1:] + old_any["args"][:1]
        with self.assertRaises(AssertionError):
            validate_step_release_first(old_order)

        swapped_later = copy.deepcopy(data)
        swapped_any = _find_step_dispatch_any(swapped_later)
        swapped_any["args"][1], swapped_any["args"][2] = (
            swapped_any["args"][2],
            swapped_any["args"][1],
        )
        validate_step_release_first(swapped_later)

    def test_synthetic_step_accepts_release_first_and_later_arm_changes(self):
        # Standard layout matching quint/pachinko.qnt.
        validate_step_release_first(
            self._model(self._step_with_arms([self._arm("release"), self._arm("publish"), self._arm("pull")]))
        )
        # Two later arms swapped must pass (only the first arm is pinned).
        validate_step_release_first(
            self._model(self._step_with_arms([self._arm("release"), self._arm("pull"), self._arm("publish")]))
        )
        # Later actions appended, including a nested `any` inside a later arm, must pass.
        nested_later = self._app("actionAny", self._arm("ack"), self._arm("nack"))
        validate_step_release_first(
            self._model(
                self._step_with_arms(
                    [self._arm("release"), self._arm("publish"), self._arm("pull"), nested_later]
                )
            )
        )
        # Direct `any` without outer `all`, and bare `release(...)` call as arm 0, must pass.
        bare_release = self._app("release", self._name("consumer"), self._name("lease"))
        validate_step_release_first(
            self._model(self._app("actionAny", bare_release, self._arm("publish")))
        )

    def test_synthetic_step_refuses_old_order_and_nested_release(self):
        release_call = self._app("release", self._name("consumer"), self._name("lease"))
        publish_call = self._app("publish", self._name("tag"))
        cases = [
            ("old order (publish first)", [self._arm("publish"), self._arm("pull"), self._arm("release")]),
            (
                "release only as argument to publish",
                [self._app("actionAll", self._app("publish", release_call)), self._arm("pull")],
            ),
            (
                "release only inside wrapper call",
                [self._app("actionAll", self._app("wrapper", release_call)), self._arm("pull")],
            ),
            (
                "release only inside assign rhs",
                [
                    self._app("actionAll", publish_call, self._app("assign", self._name("last"), release_call)),
                    self._arm("pull"),
                ],
            ),
            (
                "release only inside ite branch",
                [
                    self._app("actionAll", self._app("ite", self._name("cond"), publish_call, release_call)),
                    self._arm("pull"),
                ],
            ),
            (
                "release only inside nested any in first arm",
                [
                    self._app("actionAll", self._app("actionAny", publish_call, release_call)),
                    self._arm("pull"),
                ],
            ),
            (
                "nested any beside direct release in first arm",
                [
                    self._app("actionAll", self._app("actionAny", publish_call, release_call), release_call),
                    self._arm("pull"),
                ],
            ),
            (
                "release only inside let binding rhs of first arm",
                [
                    self._let("r", "val", release_call, self._arm("publish")),
                    self._arm("pull"),
                ],
            ),
            (
                "bare name reference instead of release call",
                [
                    self._app("actionAll", self._name("release"), self._app("assign", self._name("prev"), self._name("state"))),
                    self._arm("pull"),
                ],
            ),
        ]
        for label, arms in cases:
            with self.subTest(case=label):
                with self.assertRaises(AssertionError):
                    validate_step_release_first(self._model(self._step_with_arms(arms)))

    def test_synthetic_step_fails_closed_on_missing_duplicate_or_unreadable_shapes(self):
        valid_any = self._app("actionAny", self._arm("release"), self._arm("publish"))
        second_any = self._app("actionAny", self._arm("pull"), self._arm("publish"))
        cases = [
            ("non-dict root", []),
            ("parsed errors present", {"errors": ["syntax error"], "modules": []}),
            ("missing modules", {"stage": "parsing"}),
            ("missing pachinko module", {"modules": [{"name": "other", "declarations": []}]}),
            (
                "duplicate pachinko module",
                {
                    "modules": [
                        {"name": "pachinko", "declarations": []},
                        {"name": "pachinko", "declarations": []},
                    ]
                },
            ),
            ("non-list declarations", {"modules": [{"name": "pachinko", "declarations": {}}]}),
            ("no step declaration", self._model(valid_any, include_step=False)),
            (
                "duplicate step declaration",
                self._model(
                    valid_any,
                    extra_decls=[{"id": 11, "kind": "def", "name": "step", "qualifier": "action", "expr": valid_any}],
                ),
            ),
            ("step not action qualifier", self._model(valid_any, qualifier="val")),
            (
                "parameterized step (lambda)",
                self._model({"id": 1, "kind": "lambda", "params": [], "qualifier": "action", "expr": valid_any}),
            ),
            (
                "step missing expr",
                {
                    "modules": [
                        {
                            "name": "pachinko",
                            "declarations": [{"id": 10, "kind": "def", "name": "step", "qualifier": "action"}],
                        }
                    ]
                },
            ),
            ("no any in step", self._model(self._arm("release"))),
            ("two any siblings in actionAll", self._model(self._app("actionAll", valid_any, second_any))),
            (
                "two anys via nested actionAll",
                self._model(self._app("actionAll", valid_any, self._app("actionAll", second_any))),
            ),
            (
                "any hidden inside ite at dispatch level",
                self._model(
                    self._app("actionAll", valid_any, self._app("ite", self._name("c"), second_any, self._arm("pull")))
                ),
            ),
            (
                "any hidden inside let binding rhs",
                self._model(self._let("h", "action", second_any, valid_any)),
            ),
            ("unknown expression kind", self._model({"id": 1, "kind": "bogus"})),
            ("malformed app missing opcode", self._model({"id": 1, "kind": "app", "args": []})),
            ("malformed app non-list args", self._model({"id": 1, "kind": "app", "opcode": "actionAny", "args": {}})),
            ("empty actionAny", self._model(self._app("actionAny"))),
            ("empty actionAll", self._model(self._app("actionAll"))),
            ("malformed let missing opdef", self._model({"id": 1, "kind": "let", "expr": valid_any})),
            (
                "malformed nested node in first arm",
                self._model(
                    self._app(
                        "actionAny",
                        self._app("actionAll", self._app("release", {"id": 1, "kind": "bogus"})),
                    )
                ),
            ),
        ]
        for label, bad_data in cases:
            with self.subTest(case=label):
                with self.assertRaises(AssertionError):
                    validate_step_release_first(bad_data)


if __name__ == "__main__":
    unittest.main()
