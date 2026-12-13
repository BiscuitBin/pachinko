"""Offline unit tests for scripts/verify-quint-model.py (gate 21, decision 0022).

Run by scripts/check-quint.sh through `just check-quint` using pixi's Python
(`python -I -B -m unittest discover -s scripts/tests -t scripts/tests -p 'test_*.py'`).
Standard library only.
"""

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HELPER = os.path.join(REPO_ROOT, "scripts", "verify-quint-model.py")
RUNNER = os.path.join(REPO_ROOT, "scripts", "verify-quint.sh")

HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_C = "c" * 64
HEX_D = "d" * 64
HEX_ZERO = "0" * 64

SAMPLE_SLUGS_29 = [
    "qm03-claim-ignores-held-lease",
    "qm03-claim-leaves-pocket-queued",
    "qm04-equal-rank-publish-replaces-payload",
    "qm04-higher-rank-on-leased-pocket-shed-as-stale",
    "qm04-identical-stale-publish-lost",
    "qm04-new-key-reuses-position",
    "qm04-new-pocket-counter-short",
    "qm04-stale-publish-dropped-silently",
    "qm04-supersede-moves-position",
    "qm05-batch-exceeds-cap",
    "qm05-batch-skips-oldest",
    "qm05-empty-batch-not-answered",
    "qm05-held-key-handed-again",
    "qm05-lease-holder-told-no-pocket",
    "qm05-release-leaves-record-held",
    "qm05-second-consumer-handed-leased-pocket",
    "qm05-stale-publish-requeues-held-record",
    "qm05-zero-pull-batch",
    "qm23-release-frees-other-leases",
    "t46-pull-below-one-claims-pocket",
    "t46-pull-claims-nothing-answers-no-pocket",
    "t48-drop-stale-accepts-out-of-range-rank",
    "t48-held-record-keeps-out-of-range-rank",
    "t48-publish-accepts-out-of-range-rank",
    "t48-supersede-accepts-out-of-range-rank",
    "t48-valid-rank-refuses-lower-endpoint",
    "t50-claim-gives-lower-lease-id",
    "t50-claim-reuses-last-lease-id",
    "t50-claim-skips-last-lease-id",
]


def run_helper(*args):
    return subprocess.run(
        [sys.executable, "-I", "-B", HELPER, *args],
        capture_output=True,
        text=True,
        check=False,
    )


def write_lines(path, lines):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.writelines(line + "\n" for line in lines)


def read_lines(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read().splitlines()


def fake_sha(slug):
    return hashlib.sha256(slug.encode("utf-8")).hexdigest()


def make_receipt(path, part_blocks, seconds=1):
    lines = [
        "verify-quint-receipt 1",
        f"model {HEX_A}",
        f"bounds {HEX_B}",
        f"runner {HEX_C}",
        f"helper {HEX_D}",
    ]
    for part_name, items in part_blocks:
        lines.append(f"part {part_name}")
        lines.extend(items)
    lines.append(f"seconds {seconds}")
    write_lines(path, lines)


class CutAndPartitionTests(unittest.TestCase):
    def test_cut_and_partition_plain_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "properties")
            out_dir = os.path.join(tmp, "cut")
            os.mkdir(out_dir)
            write_lines(src, ["Alpha", "Beta", "Gamma", "Delta", "Epsilon"])

            res = run_helper("cut", src, "2", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(read_lines(os.path.join(out_dir, "1")), ["Alpha", "Gamma", "Epsilon"])
            self.assertEqual(read_lines(os.path.join(out_dir, "2")), ["Beta", "Delta"])

            part = run_helper("partition", src, os.path.join(out_dir, "1"), os.path.join(out_dir, "2"))
            self.assertEqual(part.returncode, 0, part.stdout + part.stderr)

    def test_cut_and_partition_mutant_slugs_29_into_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_29)

            res = run_helper("cut", src, "4", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            shard_paths = [os.path.join(out_dir, str(k)) for k in range(1, 5)]
            shards = [read_lines(p) for p in shard_paths]
            self.assertEqual([len(s) for s in shards], [8, 7, 7, 7])
            self.assertIn("qm23-release-frees-other-leases", shards[2])

            part = run_helper("partition", src, *shard_paths)
            self.assertEqual(part.returncode, 0, part.stdout + part.stderr)

    def test_cut_slugs_refuses_more_shards_than_patches(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_29)

            res = run_helper("cut", src, "30", out_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("more shards than", res.stdout)

    def test_partition_slugs_refuses_dropped_and_foreign_slug(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_29[:6])

            res = run_helper("cut", src, "2", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            s1 = os.path.join(out_dir, "1")
            s2 = os.path.join(out_dir, "2")

            # Dropped slug
            dropped = read_lines(s1)
            missing = dropped.pop()
            write_lines(s1, dropped)
            bad_drop = run_helper("partition", src, s1, s2)
            self.assertEqual(bad_drop.returncode, 1)
            self.assertIn("is in no shard", bad_drop.stdout)
            self.assertIn(missing, bad_drop.stdout)

            # Foreign slug
            write_lines(s1, dropped + [missing, "qm99-not-in-list"])
            bad_foreign = run_helper("partition", src, s1, s2)
            self.assertEqual(bad_foreign.returncode, 1)
            self.assertIn("is not in the list", bad_foreign.stdout)

    def test_cut_refuses_malformed_item(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "bad")
            out_dir = os.path.join(tmp, "out")
            os.mkdir(out_dir)
            write_lines(src, ["Bad-Mixed-Case"])

            res = run_helper("cut", src, "1", out_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("FAILED:", res.stdout)


class JoinMutantShardsTests(unittest.TestCase):
    def build_fixture(self, tmp, instances_spec, m_shards_by_inst, mutants_by_inst, whole=False):
        """Builds inputs and matching green receipts for `join`."""
        digests = os.path.join(tmp, "digests")
        write_lines(digests, [f"model {HEX_A}", f"bounds {HEX_B}", f"runner {HEX_C}", f"helper {HEX_D}"])

        bounds = os.path.join(tmp, "bounds")
        write_lines(bounds, [f"{inst} {bound}" for inst, bound, _ps in instances_spec])

        shards = os.path.join(tmp, "shards")
        write_lines(shards, [f"{inst} {ps}" for inst, _bound, ps in instances_spec])

        props = ["Alpha", "Beta", "Gamma", "Delta"]
        properties = os.path.join(tmp, "properties")
        write_lines(properties, props)

        wits = ["witness_One", "witness_Two"]
        witnesses = os.path.join(tmp, "witnesses")
        write_lines(witnesses, wits)

        cut_dir = os.path.join(tmp, "cut")
        os.mkdir(cut_dir)
        pass_shards = {}
        for inst, _bound, ps in instances_spec:
            inst_cut = os.path.join(cut_dir, inst)
            os.mkdir(inst_cut)
            res = run_helper("cut", properties, str(ps), inst_cut)
            self.assertEqual(res.returncode, 0, res.stdout)
            for k in range(1, ps + 1):
                pass_shards[(inst, k)] = read_lines(os.path.join(inst_cut, str(k)))

        # Build mutants.expected in sorted slug order
        all_mutants = []
        for inst, slugs in mutants_by_inst.items():
            for slug in slugs:
                all_mutants.append((slug, inst, "Alpha", fake_sha(slug)))
        all_mutants.sort(key=lambda row: row[0])
        mutants_file = os.path.join(tmp, "mutants.expected")
        write_lines(mutants_file, [f"{s} {i} {p} {h}" for s, i, p, h in all_mutants])

        mshards_file = os.path.join(tmp, "mshards")
        mshards_lines = []
        mcut_dir = os.path.join(tmp, "mcut")
        os.mkdir(mcut_dir)
        mutant_shards = {}
        for inst, _bound, _ps in instances_spec:
            inst_slugs = [s for s, i, _p, _h in all_mutants if i == inst]
            if inst in m_shards_by_inst:
                mshards_lines.append(f"{inst} {m_shards_by_inst[inst]}")
            if inst_slugs and inst in m_shards_by_inst:
                slugs_path = os.path.join(mcut_dir, f"{inst}.slugs")
                write_lines(slugs_path, inst_slugs)
                inst_mcut = os.path.join(mcut_dir, inst)
                os.mkdir(inst_mcut)
                ms = m_shards_by_inst[inst]
                res = run_helper("cut", slugs_path, str(ms), inst_mcut)
                self.assertEqual(res.returncode, 0, res.stdout)
                for k in range(1, ms + 1):
                    mutant_shards[(inst, k)] = read_lines(os.path.join(inst_mcut, str(k)))
        write_lines(mshards_file, mshards_lines)

        receipts_dir = os.path.join(tmp, "receipts")
        os.mkdir(receipts_dir)
        sha_map = {s: (i, p, h) for s, i, p, h in all_mutants}
        whole_blocks = []

        for inst, bound, ps in instances_spec:
            for k in range(1, ps + 1):
                pname = f"{inst}.pass-{k}of{ps}"
                p_items = [f"pass {inst} {bound} {' '.join(pass_shards[(inst, k)])}"]
                if whole:
                    block_items = ([f"canary {inst} {bound} {len(props) + 1}"] if k == 1 else []) + p_items
                    whole_blocks.append((pname, block_items))
                else:
                    block_items = [f"canary {inst} {bound} {len(props) + 1}"] + p_items
                    make_receipt(os.path.join(receipts_dir, f"{pname}.receipt"), [(pname, block_items)], seconds=2)
            wname = f"{inst}.witnesses"
            w_items = [f"witness {inst} {bound} {w}" for w in wits]
            if whole:
                whole_blocks.append((wname, w_items))
            else:
                make_receipt(os.path.join(receipts_dir, f"{wname}.receipt"), [(wname, w_items)], seconds=3)

        for inst, bound, _ps in instances_spec:
            inst_slugs = [s for s, i, _p, _h in all_mutants if i == inst]
            if not inst_slugs or inst not in m_shards_by_inst:
                continue
            ms = m_shards_by_inst[inst]
            for k in range(1, ms + 1):
                mname = f"{inst}.mutants-{k}of{ms}"
                m_items = [
                    f"mutant {slug} {sha_map[slug][0]} {bound} {sha_map[slug][1]} {sha_map[slug][2]}"
                    for slug in mutant_shards[(inst, k)]
                ]
                if whole:
                    whole_blocks.append((mname, m_items))
                else:
                    make_receipt(os.path.join(receipts_dir, f"{mname}.receipt"), [(mname, m_items)], seconds=4)

        if whole:
            make_receipt(os.path.join(receipts_dir, "whole.receipt"), whole_blocks, seconds=10)

        out = os.path.join(tmp, "join.out")
        args = [
            "join",
            receipts_dir,
            "quint",
            digests,
            bounds,
            shards,
            cut_dir,
            mshards_file,
            mcut_dir,
            properties,
            witnesses,
            mutants_file,
            out,
        ]
        return args, receipts_dir, out, mutant_shards, mutants_file

    def test_join_four_mutant_shards_parts_and_whole(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 4},
                {"pachinko_walk": SAMPLE_SLUGS_29},
                whole=False,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            # 2*(1 canary + 1 pass) + 2 witnesses + 29 mutants = 35 runs; 2 + 1 + 4 = 7 receipts
            self.assertEqual(read_lines(out), ["runs 35", "receipts 7", "seconds 23"])

        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 4},
                {"pachinko_walk": SAMPLE_SLUGS_29},
                whole=True,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            # 1 canary + 2 passes + 2 witnesses + 29 mutants = 34 runs; 1 receipt
            self.assertEqual(read_lines(out), ["runs 34", "receipts 1", "seconds 10"])

    def test_join_single_mutant_shard_default_1of1(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 1},
                {"pachinko_walk": SAMPLE_SLUGS_29[:4]},
                whole=False,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            # 2*2 + 2 + 4 = 10 runs; 2 + 1 + 1 = 4 receipts
            self.assertEqual(read_lines(out), ["runs 10", "receipts 4", "seconds 11"])

    def test_join_refuses_swapped_mutant_parts(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 4},
                {"pachinko_walk": SAMPLE_SLUGS_29},
                whole=False,
            )
            r1 = os.path.join(rdir, "pachinko_walk.mutants-1of4.receipt")
            r2 = os.path.join(rdir, "pachinko_walk.mutants-2of4.receipt")
            t1 = read_lines(r1)
            t2 = read_lines(r2)
            write_lines(r1, ["part pachinko_walk.mutants-2of4" if l == "part pachinko_walk.mutants-1of4" else l for l in t1])
            write_lines(r2, ["part pachinko_walk.mutants-1of4" if l == "part pachinko_walk.mutants-2of4" else l for l in t2])

            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("belongs to another part", res.stdout)
            self.assertIn("pachinko_walk.mutants-2of4", res.stdout)

    def test_join_refuses_duplicate_altered_and_dropped_mutant(self):
        # Duplicate mutant in two receipts (Check 4 fires before Check 7)
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_29[:6]},
            )
            r1 = os.path.join(rdir, "pachinko_walk.mutants-1of2.receipt")
            r2 = os.path.join(rdir, "pachinko_walk.mutants-2of2.receipt")
            dup_slug = mshards[("pachinko_walk", 2)][-1]
            dup_line = [l for l in read_lines(r2) if l.startswith(f"mutant {dup_slug} ")][0]
            r1_lines = read_lines(r1)
            write_lines(r1, r1_lines[:-1] + [dup_line, r1_lines[-1]])

            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("two receipts", res.stdout)
            self.assertIn(dup_slug, res.stdout)

        # Altered patch digest
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_29[:6]},
            )
            r2 = os.path.join(rdir, "pachinko_walk.mutants-2of2.receipt")
            slug = mshards[("pachinko_walk", 2)][0]
            lines = [
                f"{l.rsplit(' ', 1)[0]} {HEX_ZERO}" if l.startswith(f"mutant {slug} ") else l
                for l in read_lines(r2)
            ]
            write_lines(r2, lines)

            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("was made on another", res.stdout)
            self.assertIn(slug, res.stdout)

        # Patch dropped from expected mutants after receipts were written
        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, _out, mshards, mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_29[:6]},
            )
            dropped = mshards[("pachinko_walk", 2)][-1]
            kept = [l for l in read_lines(mfile) if not l.startswith(f"{dropped} ")]
            write_lines(mfile, kept)
            # Re-cut mcut to match the 5 remaining patches, as the runner's --join static checks do
            mcut_dir = args[8]
            kept_slugs = [l.split(" ", 1)[0] for l in kept]
            slugs_path = os.path.join(mcut_dir, "pachinko_walk.slugs")
            write_lines(slugs_path, kept_slugs)
            inst_mcut = os.path.join(mcut_dir, "pachinko_walk")
            for f in os.listdir(inst_mcut):
                os.unlink(os.path.join(inst_mcut, f))
            self.assertEqual(run_helper("cut", slugs_path, "2", inst_mcut).returncode, 0)

            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("is not a patch of", res.stdout)
            self.assertIn(dropped, res.stdout)

    def test_join_refuses_missing_pass_receipt_beside_green_mutants(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_29[:6]},
            )
            os.unlink(os.path.join(rdir, "pachinko_walk.pass-2of2.receipt"))
            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("no receipt for pachinko_walk.pass-2of2", res.stdout)

    def test_join_second_instance_without_patches_both_orders(self):
        # Review finding (a): instance with 0 patches has no mutants part regardless of order
        for instances_spec in (
            [("pachinko_walk", 5, 2), ("pachinko_scratch", 5, 1)],
            [("pachinko_alpha", 5, 1), ("pachinko_walk", 5, 2)],
        ):
            empty_inst = [i for i, _, _ in instances_spec if i != "pachinko_walk"][0]
            with tempfile.TemporaryDirectory() as tmp:
                args, rdir, out, _mshards, _mfile = self.build_fixture(
                    tmp,
                    instances_spec,
                    {"pachinko_walk": 2},
                    {"pachinko_walk": SAMPLE_SLUGS_29[:4]},
                )
                res = run_helper(*args)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                # Also refuses an explicit mshards entry for the 0-patch instance
                mshards_file = args[7]
                write_lines(mshards_file, read_lines(mshards_file) + [f"{empty_inst} 1"])
                bad = run_helper(*args)
                self.assertEqual(bad.returncode, 1)
                self.assertIn("more shards than", bad.stdout)

                # Restore mshards and verify a foreign mutants-1of1 receipt for empty_inst is refused
                write_lines(mshards_file, ["pachinko_walk 2"])
                make_receipt(
                    os.path.join(rdir, f"{empty_inst}.mutants-1of1.receipt"),
                    [(f"{empty_inst}.mutants-1of1", [])],
                )
                bad_part = run_helper(*args)
                self.assertEqual(bad_part.returncode, 1)
                self.assertIn(f"{empty_inst}.mutants-1of1", bad_part.stdout)
                self.assertIn("is not a part of", bad_part.stdout)


def build_synthetic_ast(instances):
    """Minimal Quint AST JSON accepted by verify-quint-model.py lists/same."""
    base_decls = [
        {
            "id": 1,
            "kind": "typedef",
            "name": "Rule",
            "type": {"kind": "sum", "fields": {"fields": [{"fieldName": "StepOne"}]}},
        },
        {"id": 2, "kind": "def", "name": "guard_StepOne", "qualifier": "val", "expr": {"id": 20, "kind": "bool", "value": True}},
        {"id": 3, "kind": "def", "name": "effect_StepOne", "qualifier": "val", "expr": {"id": 21, "kind": "bool", "value": True}},
        {
            "id": 4,
            "kind": "def",
            "name": "witness_StepOne",
            "qualifier": "val",
            "expr": {
                "id": 22,
                "kind": "app",
                "opcode": "contains",
                "args": [{"id": 23, "kind": "name", "name": "fired"}, {"id": 24, "kind": "name", "name": "StepOne"}],
            },
        },
        {"id": 5, "kind": "def", "name": "Canary", "qualifier": "val", "expr": {"id": 25, "kind": "bool", "value": False}},
        {"id": 6, "kind": "def", "name": "FiredMatchesGuards", "qualifier": "val", "expr": {"id": 26, "kind": "bool", "value": True}},
        {"id": 7, "kind": "def", "name": "UnansweredStepChangesNothing", "qualifier": "val", "expr": {"id": 27, "kind": "bool", "value": True}},
        {"id": 8, "kind": "def", "name": "Alpha", "qualifier": "val", "expr": {"id": 28, "kind": "bool", "value": True}},
    ]
    modules = [{"id": 100, "name": "pachinko", "declarations": base_decls}]
    for idx, inst in enumerate(instances, start=1):
        modules.append(
            {
                "id": 100 + idx,
                "name": inst,
                "declarations": [{"id": 200 + idx, "kind": "instance", "protoName": "pachinko"}],
            }
        )
    return {"modules": modules, "errors": []}


FAKE_JUST_SCRIPT = """#!{python}
import json
import os
import sys

args = sys.argv[1:]
if len(args) < 2 or args[0] != "quint":
    sys.stderr.write(f"fake just: unexpected args {{args!r}}\\n")
    sys.exit(2)

sub = args[1]
if sub == "typecheck":
    target = os.environ.get("FAKE_MUTATE_ON_TYPECHECK")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write("\\n# mutated during typecheck\\n")
    sys.exit(0)
if sub == "parse":
    out_path = None
    for a in args[2:]:
        if a.startswith("--out="):
            out_path = a.split("=", 1)[1]
    if not out_path:
        sys.exit(2)
    with open(os.environ["FAKE_AST_JSON"], "r", encoding="utf-8") as src:
        data = src.read()
    with open(out_path, "w", encoding="utf-8") as dst:
        dst.write(data)
    sys.exit(0)
if sub == "verify":
    target = os.environ.get("FAKE_MUTATE_ON_VERIFY")
    if target:
        with open(target, "a", encoding="utf-8") as handle:
            handle.write("\\n# mutated during verify\\n")
    model_path = args[2]
    port = None
    observation = None
    invariants = []
    i = 3
    while i < len(args):
        a = args[i]
        if a.startswith("--server-endpoint=localhost:"):
            port = a.split(":", 1)[1]
        elif a.startswith("--observation="):
            observation = a.split("=", 1)[1]
        elif a == "--invariants":
            invariants = args[i + 1:]
            break
        i += 1
    print("No running Apalache server found, launching...")
    print(f"Launching Apalache server on localhost:{{port}}")
    print("Started Apalache server on pid=12345")
    print(f"The Apalache server is running on port {{port}}. Press Ctrl-C to stop.")
    if observation is not None:
        print(f"[observed] Observed {{observation}}, which stopped the run (1ms).")
        sys.exit(0)
    if "Canary" in invariants:
        print(f"State 0: Checking {{len(invariants)}} state invariants ...")
        print("  \\u274c Canary")
        print("error: found a counterexample")
        print("[violation] Found an issue (1ms).")
        sys.exit(1)
    if os.sep + "m" + os.sep in model_path:
        prop = invariants[0]
        print(f"  \\u274c {{prop}}")
        print("error: found a counterexample")
        print("[violation] Found an issue (1ms).")
        sys.exit(1)
    print(f"State 0: Checking {{len(invariants)}} state invariants ...")
    print("[ok] No violation found (1ms).")
    sys.exit(0)
sys.exit(2)
"""


def make_patch_text(slug, inst, prop, line_no):
    return (
        f"# mutant: {slug}\n"
        f"# instance: {inst}\n"
        f"# property: {prop}\n"
        "--- a/quint/pachinko.qnt\n"
        "+++ b/quint/pachinko.qnt\n"
        f"@@ -{line_no},3 +{line_no},3 @@\n"
        f" line {line_no}\n"
        f"-line {line_no + 1}\n"
        f"+mutated {slug}\n"
        f" line {line_no + 2}\n"
    )


class RunnerMutantShardTests(unittest.TestCase):
    def available_shells(self):
        shells = [sh for sh in ("dash", "bash") if shutil.which(sh)]
        return shells or ["sh"]

    def make_workspace(self, tmp, instances, verify_lines, patch_specs):
        fakebin = os.path.join(tmp, "bin")
        os.mkdir(fakebin)
        just_path = os.path.join(fakebin, "just")
        with open(just_path, "w", encoding="utf-8") as handle:
            handle.write(FAKE_JUST_SCRIPT.format(python=sys.executable))
        os.chmod(just_path, stat.S_IRWXU)
        py_link = os.path.join(fakebin, "python")
        os.symlink(sys.executable, py_link)

        ast_path = os.path.join(tmp, "ast.json")
        with open(ast_path, "w", encoding="utf-8") as handle:
            json.dump(build_synthetic_ast(instances), handle)

        model_dir = os.path.join(tmp, "model")
        mutants_dir = os.path.join(model_dir, "mutants")
        os.makedirs(mutants_dir)
        write_lines(os.path.join(model_dir, "pachinko.qnt"), [f"line {i}" for i in range(1, 30)])
        write_lines(os.path.join(model_dir, "verify.txt"), verify_lines)
        for idx, (slug, inst, prop) in enumerate(patch_specs):
            p = os.path.join(mutants_dir, f"{slug}.patch")
            with open(p, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(make_patch_text(slug, inst, prop, 1 + idx * 3))

        receipts_dir = os.path.join(tmp, "receipts")
        os.mkdir(receipts_dir)

        env = os.environ.copy()
        env["PATH"] = fakebin + os.pathsep + env.get("PATH", "")
        env["FAKE_AST_JSON"] = ast_path
        return model_dir, receipts_dir, env

    def run_runner(self, shell, env, *args):
        return subprocess.run(
            [shell, RUNNER, *args],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def test_runner_parts_join_and_whole_across_shells(self):
        patches = [
            ("qm01-first", "pachinko_walk", "Alpha"),
            ("qm02-second", "pachinko_walk", "Alpha"),
            ("qm03-third", "pachinko_walk", "Alpha"),
        ]
        shells = self.available_shells()
        for idx, shell in enumerate(shells):
            with tempfile.TemporaryDirectory() as tmp:
                model_dir, receipts_dir, env = self.make_workspace(
                    tmp,
                    ["pachinko_walk"],
                    [
                        "pachinko_walk max-steps=5",
                        "pachinko_walk pass-shards=2",
                        "pachinko_walk mutant-shards=2",
                    ],
                    patches,
                )
                # Whole mode: 1 canary + 2 pass + 1 witness + 3 mutants = 7 runs, 1 receipt
                whole = self.run_runner(shell, env, "--whole", model_dir)
                self.assertEqual(whole.returncode, 0, whole.stdout + whole.stderr)
                self.assertIn("7 runs, 1 receipt", whole.stdout)
                # Caught lines appear shard by shard (1of2: qm01, qm03; 2of2: qm02)
                caught = [
                    line.split(": caught by ", 1)[0].replace("verify-quint: ", "")
                    for line in whole.stdout.splitlines()
                    if ": caught by " in line
                ]
                self.assertEqual(caught, ["qm01-first", "qm03-third", "qm02-second"])

                if idx == 0:
                    # Part mode + join: 2*(1+1) + 1 + 3 = 8 runs, 5 receipts
                    for part in (
                        "pachinko_walk.pass-1of2",
                        "pachinko_walk.pass-2of2",
                        "pachinko_walk.witnesses",
                        "pachinko_walk.mutants-1of2",
                        "pachinko_walk.mutants-2of2",
                    ):
                        res = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                    joined = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
                    self.assertEqual(joined.returncode, 0, joined.stdout + joined.stderr)
                    self.assertIn("8 runs, 5 receipts", joined.stdout)

    def test_runner_second_instance_without_patches_and_default_1of1(self):
        # Review finding (a): dispatch counts patches of requested instance, not the loop's last
        patches = [("qm01-first", "pachinko_walk", "Alpha")]
        shells = self.available_shells()
        for idx, instances in enumerate((
            ["pachinko_walk", "pachinko_scratch"],
            ["pachinko_alpha", "pachinko_walk"],
        )):
            empty_inst = [i for i in instances if i != "pachinko_walk"][0]
            shell = shells[idx % len(shells)]
            with tempfile.TemporaryDirectory() as tmp:
                model_dir, receipts_dir, env = self.make_workspace(
                    tmp,
                    instances,
                    [f"{inst} max-steps=5" for inst in instances],
                    patches,
                )
                # Without mutant-shards line, pachinko_walk.mutants-1of1 succeeds
                ok = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of1", receipts_dir, model_dir)
                self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
                self.assertIn("1 runs; a receipt, not a verdict", ok.stdout)

                # The 0-patch instance has no mutants part
                bad = self.run_runner(shell, env, "--part", f"{empty_inst}.mutants-1of1", receipts_dir, model_dir)
                self.assertEqual(bad.returncode, 1)
                self.assertIn("is not a part of", bad.stdout)

                # Adding mutant-shards=1 for the 0-patch instance fails with more shards than
                verify_txt = os.path.join(model_dir, "verify.txt")
                write_lines(verify_txt, read_lines(verify_txt) + [f"{empty_inst} mutant-shards=1"])
                bad_cfg = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
                self.assertEqual(bad_cfg.returncode, 1)
                self.assertIn("more shards than", bad_cfg.stdout)

    def test_runner_mutant_shards_validation_and_per_shard_checks(self):
        patches = [
            ("qm01-first", "pachinko_walk", "Alpha"),
            ("qm02-second", "pachinko_walk", "Alpha"),
        ]
        shell = self.available_shells()[0]

        # mutant-shards=0, duplicate, unknown instance, too many shards, wrong part name
        for bad_line, expected_msg in (
            ("pachinko_walk mutant-shards=0", "count of 0 mutant shards"),
            ("pachinko_other mutant-shards=1", "which the model does not have"),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                model_dir, receipts_dir, env = self.make_workspace(
                    tmp, ["pachinko_walk"], ["pachinko_walk max-steps=5", bad_line], patches
                )
                res = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
                self.assertEqual(res.returncode, 1)
                self.assertIn(expected_msg, res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=1", "pachinko_walk mutant-shards=2"],
                patches,
            )
            res = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("second count of mutant shards", res.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=3"],
                patches,
            )
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of3", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("more shards than", res.stdout)

        # Wrong count / out-of-range part names
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            for bad_part in (
                "pachinko_walk.mutants-1of1",
                "pachinko_walk.mutants-3of2",
                "pachinko_walk.mutants-0of2",
            ):
                res = self.run_runner(shell, env, "--part", bad_part, receipts_dir, model_dir)
                self.assertEqual(res.returncode, 1)
                self.assertIn("is not a part of", res.stdout)

        # Per-shard check: broken hunk in shard 2 does NOT fail shard 1; NUL byte in shard 2 DOES fail shard 1
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            p2 = os.path.join(model_dir, "mutants", "qm02-second.patch")
            with open(p2, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    "# mutant: broken\n# instance: pachinko_walk\n# property: Alpha\n"
                    "--- a/quint/pachinko.qnt\n+++ b/quint/pachinko.qnt\n"
                    "@@ -1,1 +1,1 @@\n-does not exist\n+nope\n"
                )
            ok1 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(ok1.returncode, 0, ok1.stdout + ok1.stderr)
            fail2 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-2of2", receipts_dir, model_dir)
            self.assertEqual(fail2.returncode, 1)
            self.assertIn("does not apply", fail2.stdout)

            # Review finding (b): NUL byte in another shard's hunk fails every mutants part
            with open(p2, "wb") as handle:
                handle.write(make_patch_text("qm02-second", "pachinko_walk", "Alpha", 2).encode("utf-8") + b"\x00")
            rdir2 = os.path.join(tmp, "receipts2")
            os.mkdir(rdir2)
            nul1 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", rdir2, model_dir)
            self.assertEqual(nul1.returncode, 1)
            self.assertIn("holds a NUL byte", nul1.stdout)


class DigestRecheckTests(unittest.TestCase):
    def test_check_digests_passes_and_fails_on_changed_or_missing_fixed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = {
                "model": os.path.join(tmp, "pachinko.qnt"),
                "bounds": os.path.join(tmp, "verify.txt"),
                "runner": os.path.join(tmp, "verify-quint.sh"),
                "helper": os.path.join(tmp, "verify-quint-model.py"),
            }
            for key, path in paths.items():
                write_lines(path, [f"initial {key}"])
            digests = os.path.join(tmp, "digests")
            pair_args = [
                "model", paths["model"],
                "bounds", paths["bounds"],
                "runner", paths["runner"],
                "helper", paths["helper"],
            ]
            res = run_helper("digests", digests, *pair_args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            ok = run_helper("check-digests", digests, *pair_args)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            for key, path in paths.items():
                write_lines(path, [f"modified {key}"])
                bad = run_helper("check-digests", digests, *pair_args)
                self.assertEqual(bad.returncode, 1)
                self.assertIn(path, bad.stdout)
                self.assertIn("changed while the recipe ran", bad.stdout)
                write_lines(path, [f"initial {key}"])

            os.unlink(paths["model"])
            missing = run_helper("check-digests", digests, *pair_args)
            self.assertEqual(missing.returncode, 1)
            self.assertIn(paths["model"], missing.stdout)
            self.assertIn("changed while the recipe ran", missing.stdout)

    def test_check_patch_digests_passes_and_fails_only_for_used_patches(self):
        with tempfile.TemporaryDirectory() as tmp:
            mutants_dir = os.path.join(tmp, "mutants")
            os.mkdir(mutants_dir)
            p1 = os.path.join(mutants_dir, "qm01-first.patch")
            p2 = os.path.join(mutants_dir, "qm02-second.patch")
            write_lines(p1, ["patch one"])
            write_lines(p2, ["patch two"])
            all_slugs = os.path.join(tmp, "all.slugs")
            shard1_slugs = os.path.join(tmp, "shard1.slugs")
            write_lines(all_slugs, ["qm01-first", "qm02-second"])
            write_lines(shard1_slugs, ["qm01-first"])
            expected = os.path.join(tmp, "mutants.digests")

            res = run_helper("patch-digests", mutants_dir, all_slugs, expected)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            ok = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            # Mutating an unused shard's patch does not fail shard 1's check
            write_lines(p2, ["patch two changed"])
            still_ok = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(still_ok.returncode, 0, still_ok.stdout + still_ok.stderr)

            # Mutating a used patch fails naming the file
            write_lines(p1, ["patch one changed"])
            bad = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(p1, bad.stdout)
            self.assertIn("changed while the recipe ran", bad.stdout)

            # Removing a used patch fails naming the file
            os.unlink(p1)
            missing = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(missing.returncode, 1)
            self.assertIn(p1, missing.stdout)
            self.assertIn("changed while the recipe ran", missing.stdout)

    def test_runner_refuses_mid_run_change_and_writes_no_receipt(self):
        helper_case = RunnerMutantShardTests()
        shell = helper_case.available_shells()[0]
        patches = [
            ("qm01-first", "pachinko_walk", "Alpha"),
            ("qm02-second", "pachinko_walk", "Alpha"),
        ]

        # 1. Patch changed during check_mutant_patches (typecheck): caught because
        #    patches were hashed BEFORE check_mutant_patches read them.
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = helper_case.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            p1 = os.path.join(model_dir, "mutants", "qm01-first.patch")
            env["FAKE_MUTATE_ON_TYPECHECK"] = p1
            res = helper_case.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm01-first.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])

        # 2. Model changed during --part pass verify: fails before write-receipt, no receipt.
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = helper_case.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk pass-shards=2"],
                patches,
            )
            env["FAKE_MUTATE_ON_VERIFY"] = os.path.join(model_dir, "pachinko.qnt")
            res = helper_case.run_runner(shell, env, "--part", "pachinko_walk.pass-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("pachinko.qnt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])

        # 3. Used patch changed during --part mutants-1of2 verify: fails, no receipt.
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = helper_case.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            env["FAKE_MUTATE_ON_VERIFY"] = os.path.join(model_dir, "mutants", "qm01-first.patch")
            res = helper_case.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm01-first.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])

        # 4. Other shard's patch changed during --part mutants-1of2 verify: succeeds.
        with tempfile.TemporaryDirectory() as tmp:
            model_dir, receipts_dir, env = helper_case.make_workspace(
                tmp,
                ["pachinko_walk"],
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            env["FAKE_MUTATE_ON_VERIFY"] = os.path.join(model_dir, "mutants", "qm02-second.patch")
            res = helper_case.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(os.listdir(receipts_dir), ["pachinko_walk.mutants-1of2.receipt"])

        # 5. Bounds or patch changed during --whole verify: fails before write-receipt.
        for changed_rel, expected_name in (
            ("verify.txt", "verify.txt"),
            (os.path.join("mutants", "qm02-second.patch"), "qm02-second.patch"),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                model_dir, _receipts_dir, env = helper_case.make_workspace(
                    tmp,
                    ["pachinko_walk"],
                    ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                    patches,
                )
                env["FAKE_MUTATE_ON_VERIFY"] = os.path.join(model_dir, changed_rel)
                res = helper_case.run_runner(shell, env, "--whole", model_dir)
                self.assertEqual(res.returncode, 1)
                self.assertIn(expected_name, res.stdout)
                self.assertIn("changed while the recipe ran", res.stdout)


if __name__ == "__main__":
    unittest.main()
