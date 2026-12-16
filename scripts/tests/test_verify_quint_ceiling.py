"""Offline unit tests for T67: Quint job ceiling, cost-aware pass cut, and CI wiring.

Run by scripts/check-quint.sh through `just check-quint` using pixi's Python.
Standard library only.
"""

import ast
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
PROPERTY_COSTS = os.path.join(REPO_ROOT, "quint", "property-costs.txt")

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


def extract_model_properties(path):
    """Return the model's checked properties in source order (excluding Canary)."""
    with open(path, encoding="utf-8") as handle:
        text = handle.read()
    body = text.split("module pachinko_walk", 1)[0]
    # Quint parses no definition inside a block comment, so neither does this.
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.DOTALL)
    props = []
    for match in re.finditer(
        r"^\s*val\s+([A-Z][A-Za-z0-9_]*|effect_[A-Za-z0-9_]+)\s*=", body, re.MULTILINE
    ):
        name = match.group(1)
        if name != "Canary":
            props.append(name)
    return props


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
            costs_file = os.path.join(tmp, "property-costs.txt")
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
                "# comment\n\nA 50\nB 100\nC 100\nD 40\nE 40\nF 10\n",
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
            costs_file = os.path.join(tmp, "property-costs.txt")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)

            # D is absent from costs_file -> counts as dearest (max = 100).
            # Tie with A(100) broken by source order -> A to s1, D to s2, B(20) to s3, C(10) to s3.
            write_text(props_file, "A\nB\nC\nD\n")
            write_text(costs_file, "A 100\nB 20\nC 10\n")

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

            # Mutant slugs stay cut by position
            slugs_file = os.path.join(tmp, "slugs")
            write_text(slugs_file, "m-1\nm-2\nm-3\nm-4\nm-5\n")
            out_slugs = os.path.join(tmp, "cut-slugs")
            os.mkdir(out_slugs)
            slug_res = run_helper("cut", "--slugs", slugs_file, "2", out_slugs)
            self.assertEqual(slug_res.returncode, 0, slug_res.stdout)
            self.assertEqual(read_lines(os.path.join(out_slugs, "1")), ["m-1", "m-3", "m-5"])
            self.assertEqual(read_lines(os.path.join(out_slugs, "2")), ["m-2", "m-4"])

            # Extreme skew still leaves no shard empty
            out_skew = os.path.join(tmp, "cut-skew")
            os.mkdir(out_skew)
            skew_costs = os.path.join(tmp, "skew.txt")
            write_text(skew_costs, "A 100000\nB 1\nC 1\nD 1\n")
            res_skew = run_helper("cut", "--costs", skew_costs, props_file, "4", out_skew)
            self.assertEqual(res_skew.returncode, 0, res_skew.stdout)
            for k in (1, 2, 3, 4):
                items = read_lines(os.path.join(out_skew, str(k)))
                self.assertEqual(len(items), 1)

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
            write_text(good_costs, "A 10\nB 20\nC 30\n")
            link_costs = os.path.join(tmp, "link.txt")
            os.symlink(good_costs, link_costs)
            res = attempt(link_costs)
            self.assertEqual(res.returncode, 1)
            self.assertTrue(res.stdout.startswith("verify-quint: FAILED:"), res.stdout)
            self.assertIn("not a regular file", res.stdout)

            # Malformed, non-positive, duplicate, unknown property, empty, CR, NUL
            bad_cases = [
                ("empty", "", "empty"),
                ("comments-only", "# nothing here\n\n", "no property cost"),
                ("no-cost", "A\n", "line 1"),
                ("extra-field", "A 10 20\n", "line 1"),
                ("equals-syntax", "A=10\n", "line 1"),
                ("tab-sep", "A\t10\n", "line 1"),
                ("leading-space", " A 10\n", "line 1"),
                ("trailing-space", "A 10 \n", "line 1"),
                ("zero-cost", "A 0\n", "line 1"),
                ("negative-cost", "A -5\n", "line 1"),
                ("leading-zero-cost", "A 010\n", "line 1"),
                ("float-cost", "A 10.5\n", "line 1"),
                ("alpha-cost", "A ten\n", "line 1"),
                ("duplicate", "A 10\nA 20\n", "twice"),
                ("unknown-property", "A 10\nNotAProperty 20\n", "not a property"),
                ("canary", "A 10\nCanary 20\n", "not a property"),
                ("carriage-return", "A 10\r\n", "carriage return"),
                ("nul-byte", "A 10\x00\n", "NUL byte"),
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
            costs_file = os.path.join(tmp, "property-costs.txt")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)
            write_text(props_file, "Z\nA\n")
            write_text(costs_file, "A 10\nZ 10\n")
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

    def test_model_properties_leave_out_block_comments(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = os.path.join(tmp, "pachinko.qnt")
            write_text(model, "  val A = true\n/*\n  val B = true\n*/\n  val C = true\n")
            self.assertEqual(extract_model_properties(model), ["A", "C"])

    def test_real_property_costs_table_cuts_the_real_model(self):
        # No count, cost or sum is pinned: decision 0031 lets a property stay
        # unmeasured, and a re-timed row is not a defect. `cut` itself refuses a
        # row that names no property of the model.
        props = extract_model_properties(MODEL_QNT)
        self.assertGreater(len(props), 0)
        with open(BOUNDS, encoding="utf-8") as handle:
            shards = re.findall(r"(?m)^pachinko_walk pass-shards=([1-9][0-9]*)$", handle.read())
        self.assertEqual(len(shards), 1)

        with tempfile.TemporaryDirectory() as tmp:
            props_file = os.path.join(tmp, "props")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)
            write_text(props_file, "\n".join(props) + "\n")

            res = run_helper("cut", "--costs", PROPERTY_COSTS, props_file, shards[0], out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)

            shard_paths = [os.path.join(out_dir, str(k)) for k in range(1, int(shards[0]) + 1)]
            part_res = run_helper("partition", props_file, *shard_paths)
            self.assertEqual(part_res.returncode, 0, part_res.stdout)


class TestReceiptCostsDigestAndJoin(unittest.TestCase):
    def _build_join_fixture(self, tmp):
        model = os.path.join(tmp, "pachinko.qnt")
        bounds = os.path.join(tmp, "verify.txt")
        costs = os.path.join(tmp, "property-costs.txt")
        runner = os.path.join(tmp, "runner.sh")
        helper = os.path.join(tmp, "helper.py")
        write_text(model, "model\n")
        write_text(bounds, "pachinko_walk max-steps=5\npachinko_walk pass-shards=2\n")
        write_text(costs, "A 10\nB 100\nC 90\nD 20\n")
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
        write_text(m_shards_file, "pachinko_walk 1\n")

        m_dir = os.path.join(tmp, "mutants")
        os.mkdir(m_dir)
        write_text(os.path.join(m_dir, "m1.patch"), "patch\n")
        slugs_file = os.path.join(tmp, "slugs")
        write_text(slugs_file, "m1\n")
        pdigests = os.path.join(tmp, "patch.digests")
        self.assertEqual(run_helper("patch-digests", m_dir, slugs_file, pdigests).returncode, 0)
        m_sha = read_lines(pdigests)[0].split(" ")[1]
        write_text(mutants_file, f"m1 pachinko_walk A {m_sha}\n")

        cut_dir = os.path.join(tmp, "cut")
        os.makedirs(os.path.join(cut_dir, "pachinko_walk"))
        res_cut = run_helper(
            "cut", "--costs", costs, props_file, "2", os.path.join(cut_dir, "pachinko_walk")
        )
        self.assertEqual(res_cut.returncode, 0, res_cut.stdout)

        m_cut_dir = os.path.join(tmp, "mutant-cut")
        os.makedirs(os.path.join(m_cut_dir, "pachinko_walk"))
        self.assertEqual(
            run_helper("cut", "--slugs", slugs_file, "1", os.path.join(m_cut_dir, "pachinko_walk")).returncode,
            0,
        )

        # Cost cut of A(10), B(100), C(90), D(20) into 2 shards:
        #   B(100) -> s1 (100), C(90) -> s2 (90), D(20) -> s2 (110), A(10) -> s1 (110)
        # Source order: s1=[A, B], s2=[C, D]
        s1 = read_lines(os.path.join(cut_dir, "pachinko_walk", "1"))
        s2 = read_lines(os.path.join(cut_dir, "pachinko_walk", "2"))
        self.assertEqual((s1, s2), (["A", "B"], ["C", "D"]))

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
            "pachinko_walk.mutants-1of1.receipt": (
                "part pachinko_walk.mutants-1of1\n"
                f"mutant m1 pachinko_walk 5 A {m_sha}\n"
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
            write_text(other_costs, "A 10\nB 101\nC 90\nD 20\n")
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

            # Tampered cut_dir (positional instead of cost-cut) is refused by join --costs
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

    def test_runner_wires_property_costs_into_cut_digests_and_join(self):
        with open(RUNNER, encoding="utf-8") as handle:
            text = handle.read()
        self.assertIn("costs=$dir/property-costs.txt", text)
        self.assertIn('cut --costs "$costs"', text)
        self.assertIn('join --costs "$costs"', text)
        self.assertIn('costs "$costs"', text)
        self.assertIn('check-digests "$tmp/digests" model "$model" bounds "$bounds" costs "$costs" runner "$runner" helper "$helper"', text)
        self.assertIn('cut --slugs "$tmp/mutant-lists/$pms_inst"', text)


if __name__ == "__main__":
    unittest.main()
