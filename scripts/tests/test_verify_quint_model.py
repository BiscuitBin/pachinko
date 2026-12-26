"""Offline unit tests for scripts/verify-quint-model.py and scripts/verify-quint.sh (the `check-quint` gate, decision 0022).

Run by scripts/check-quint.sh through `just check-quint` using pixi's Python.
Standard library only.
"""

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HELPER = os.path.join(REPO_ROOT, "scripts", "verify-quint-model.py")
RUNNER = os.path.join(REPO_ROOT, "scripts", "verify-quint.sh")
CHECK_QUINT = os.path.join(REPO_ROOT, "scripts", "check-quint.sh")

HEX_A = "a" * 64
HEX_B = "b" * 64
HEX_COSTS = "e" * 64
HEX_C = "c" * 64
HEX_D = "d" * 64
HEX_ZERO = "0" * 64

SAMPLE_SLUGS_33 = [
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
    "t52-ended-foreign-lease-answers-not-yours",
    "t52-equal-rank-answers-no-answer",
    "t52-foreign-active-lease-answers-no-answer",
    "t52-rank-out-of-range-answers-no-answer",
]


def _load_helper_module():
    spec = importlib.util.spec_from_file_location("verify_quint_model", HELPER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HELPER_MOD = _load_helper_module()


class HelperResult:
    def __init__(self, returncode, stdout="", stderr=""):
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


def run_helper(*args):
    """Run verify-quint-model.py in-process, formatting Refused like the CLI."""
    try:
        HELPER_MOD.main(list(args))
    except HELPER_MOD.Refused as refusal:
        lines = [f"{HELPER_MOD.PREFIX} FAILED: {refusal.message}"]
        for detail in refusal.details:
            for line in str(detail).splitlines():
                lines.append(f"{HELPER_MOD.PREFIX}   {line}")
        return HelperResult(1, "\n".join(lines) + "\n", "")
    return HelperResult(0, "", "")


def run_helper_subprocess(*args):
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
        "verify-quint-receipt 2",
        f"model {HEX_A}",
        f"bounds {HEX_B}",
        f"costs {HEX_COSTS}",
        f"runner {HEX_C}",
        f"helper {HEX_D}",
    ]
    for part_name, items in part_blocks:
        lines.append(f"part {part_name}")
        lines.extend(items)
    lines.append(f"seconds {seconds}")
    write_lines(path, lines)


class CutAndPartitionTests(unittest.TestCase):
    def test_helper_cli_subprocess_refused_usage_and_cut(self):
        bad_usage = run_helper_subprocess("not-a-subcommand")
        self.assertEqual(bad_usage.returncode, 1)
        self.assertIn("verify-quint: FAILED: usage:", bad_usage.stdout)

        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_33[:3])
            bad_cut = run_helper_subprocess("cut", "--slugs", src, "4", out_dir)
            self.assertEqual(bad_cut.returncode, 1)
            self.assertIn("verify-quint: FAILED:", bad_cut.stdout)
            self.assertIn("more shards than", bad_cut.stdout)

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

    def test_cut_and_partition_mutant_slugs_33_into_4(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_33)

            res = run_helper("cut", "--slugs", src, "4", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

            shard_paths = [os.path.join(out_dir, str(k)) for k in range(1, 5)]
            shards = [read_lines(p) for p in shard_paths]
            self.assertEqual([len(s) for s in shards], [9, 8, 8, 8])
            self.assertIn("qm23-release-frees-other-leases", shards[2])

            part = run_helper("partition", "--slugs", src, *shard_paths)
            self.assertEqual(part.returncode, 0, part.stdout + part.stderr)

    def test_cut_slugs_refuses_more_shards_than_patches(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_33)

            res = run_helper("cut", "--slugs", src, "34", out_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("more shards than", res.stdout)

    def test_partition_slugs_refuses_dropped_and_foreign_slug(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = os.path.join(tmp, "slugs")
            out_dir = os.path.join(tmp, "mcut")
            os.mkdir(out_dir)
            write_lines(src, SAMPLE_SLUGS_33[:6])

            res = run_helper("cut", "--slugs", src, "2", out_dir)
            self.assertEqual(res.returncode, 0, res.stdout)
            s1 = os.path.join(out_dir, "1")
            s2 = os.path.join(out_dir, "2")

            dropped = read_lines(s1)
            missing = dropped.pop()
            write_lines(s1, dropped)
            bad_drop = run_helper("partition", "--slugs", src, s1, s2)
            self.assertEqual(bad_drop.returncode, 1)
            self.assertIn("is in no shard", bad_drop.stdout)
            self.assertIn(missing, bad_drop.stdout)

            write_lines(s1, dropped + [missing, "qm99-not-in-list"])
            bad_foreign = run_helper("partition", "--slugs", src, s1, s2)
            self.assertEqual(bad_foreign.returncode, 1)
            self.assertIn("is not in the list", bad_foreign.stdout)

    def test_cut_and_partition_slugs_flag_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            slugs_file = os.path.join(tmp, "slugs")
            names_file = os.path.join(tmp, "names")
            bad_file = os.path.join(tmp, "bad")
            out_dir = os.path.join(tmp, "out")
            os.mkdir(out_dir)
            write_lines(slugs_file, ["qm03-claim-ignores-held-lease"])
            write_lines(names_file, ["Alpha"])
            write_lines(bad_file, ["Bad-Mixed-Case"])

            # Without --slugs, hyphenated slugs are refused as not plain names.
            cut_plain_on_slug = run_helper("cut", slugs_file, "1", out_dir)
            self.assertEqual(cut_plain_on_slug.returncode, 1)
            self.assertIn("is not a plain name", cut_plain_on_slug.stdout)

            part_plain_on_slug = run_helper("partition", slugs_file, slugs_file)
            self.assertEqual(part_plain_on_slug.returncode, 1)
            self.assertIn("is not a plain name", part_plain_on_slug.stdout)

            # With --slugs, CamelCase plain names are refused as not mutant slugs.
            cut_slugs_on_name = run_helper("cut", "--slugs", names_file, "1", out_dir)
            self.assertEqual(cut_slugs_on_name.returncode, 1)
            self.assertIn("is not a mutant slug", cut_slugs_on_name.stdout)

            part_slugs_on_name = run_helper("partition", "--slugs", names_file, names_file)
            self.assertEqual(part_slugs_on_name.returncode, 1)
            self.assertIn("is not a mutant slug", part_slugs_on_name.stdout)

            # Malformed items are refused under both modes.
            for args in (("cut", bad_file, "1", out_dir), ("cut", "--slugs", bad_file, "1", out_dir)):
                res = run_helper(*args)
                self.assertEqual(res.returncode, 1)
                self.assertIn("FAILED:", res.stdout)


class JoinMutantShardsTests(unittest.TestCase):
    def build_fixture(self, tmp, instances_spec, m_shards_by_inst, mutants_by_inst, whole=False, mutant_costs=None):
        """Builds inputs and matching green receipts for `join`."""
        digests = os.path.join(tmp, "digests")
        write_lines(
            digests,
            [
                f"model {HEX_A}",
                f"bounds {HEX_B}",
                f"costs {HEX_COSTS}",
                f"runner {HEX_C}",
                f"helper {HEX_D}",
            ],
        )

        bounds = os.path.join(tmp, "bounds")
        write_lines(bounds, [f"{inst} {bound}" for inst, bound, _ps in instances_spec])

        shards = os.path.join(tmp, "shards")
        write_lines(shards, [f"{inst} {ps}" for inst, _bound, ps in instances_spec])

        props = ["Alpha", "Beta", "Gamma", "Delta"]
        properties = os.path.join(tmp, "properties")
        write_lines(properties, props)

        all_mutants = []
        for inst, slugs in mutants_by_inst.items():
            for slug in slugs:
                all_mutants.append((slug, inst, "Alpha", fake_sha(slug)))
        all_mutants.sort(key=lambda row: row[0])
        mutants_file = os.path.join(tmp, "mutants.expected")
        write_lines(mutants_file, [f"{s} {i} {p} {h}" for s, i, p, h in all_mutants])
        all_slugs_file = os.path.join(tmp, "mutants.all")
        write_lines(all_slugs_file, [s for s, _i, _p, _h in all_mutants])

        costs_file = os.path.join(tmp, "costs.txt")
        write_lines(
            costs_file,
            [f"property {prop} 10" for prop in props]
            + (
                [f"mutant {s} 10" for s, _i, _p, _h in all_mutants]
                if mutant_costs is None
                else [f"mutant {s} {c}" for s, c in sorted(mutant_costs.items())]
            ),
        )

        wits = ["witness_One", "witness_Two"]
        witnesses = os.path.join(tmp, "witnesses")
        write_lines(witnesses, wits)

        cut_dir = os.path.join(tmp, "cut")
        os.mkdir(cut_dir)
        pass_shards = {}
        for inst, _bound, ps in instances_spec:
            inst_cut = os.path.join(cut_dir, inst)
            os.mkdir(inst_cut)
            res = run_helper("cut", "--costs", costs_file, properties, str(ps), inst_cut)
            self.assertEqual(res.returncode, 0, res.stdout)
            for k in range(1, ps + 1):
                pass_shards[(inst, k)] = read_lines(os.path.join(inst_cut, str(k)))

        mshards_file = os.path.join(tmp, "mutant-shards")
        mshards_lines = []
        mlists_dir = os.path.join(tmp, "mutant-lists")
        mcut_dir = os.path.join(tmp, "mutant-cut")
        os.mkdir(mlists_dir)
        os.mkdir(mcut_dir)
        mutant_shards = {}
        for inst, _bound, _ps in instances_spec:
            inst_slugs = [s for s, i, _p, _h in all_mutants if i == inst]
            if inst in m_shards_by_inst:
                mshards_lines.append(f"{inst} {m_shards_by_inst[inst]}")
            if inst_slugs and inst in m_shards_by_inst:
                slugs_path = os.path.join(mlists_dir, inst)
                write_lines(slugs_path, inst_slugs)
                inst_mcut = os.path.join(mcut_dir, inst)
                os.mkdir(inst_mcut)
                ms = m_shards_by_inst[inst]
                res = run_helper(
                    "cut",
                    "--slugs",
                    "--costs",
                    costs_file,
                    "--all-slugs",
                    all_slugs_file,
                    slugs_path,
                    str(ms),
                    inst_mcut,
                )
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
            "--costs",
            costs_file,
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
                {"pachinko_walk": SAMPLE_SLUGS_33},
                whole=False,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(read_lines(out), ["runs 39", "receipts 7", "seconds 23"])

        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 4},
                {"pachinko_walk": SAMPLE_SLUGS_33},
                whole=True,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(read_lines(out), ["runs 38", "receipts 1", "seconds 10"])

    def test_join_single_mutant_shard_default_1of1(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 1},
                {"pachinko_walk": SAMPLE_SLUGS_33[:4]},
                whole=False,
            )
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(read_lines(out), ["runs 10", "receipts 4", "seconds 11"])

    def test_join_refuses_swapped_mutant_parts_and_subprocess_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 4},
                {"pachinko_walk": SAMPLE_SLUGS_33},
                whole=False,
            )
            r1 = os.path.join(rdir, "pachinko_walk.mutants-1of4.receipt")
            r2 = os.path.join(rdir, "pachinko_walk.mutants-2of4.receipt")
            t1 = read_lines(r1)
            t2 = read_lines(r2)
            write_lines(r1, ["part pachinko_walk.mutants-2of4" if l == "part pachinko_walk.mutants-1of4" else l for l in t1])
            write_lines(r2, ["part pachinko_walk.mutants-1of4" if l == "part pachinko_walk.mutants-2of4" else l for l in t2])

            res = run_helper_subprocess(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("verify-quint: FAILED:", res.stdout)
            self.assertIn("belongs to another part", res.stdout)
            self.assertIn("pachinko_walk.mutants-2of4", res.stdout)

    def test_join_refuses_positional_cut_mismatch_and_foreign_slug_in_cut(self):
        with tempfile.TemporaryDirectory() as tmp:
            slugs = SAMPLE_SLUGS_33[:4]
            args, _rdir, _out, _mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": slugs},
                whole=False,
            )
            mcut_dir = args[10]
            s1 = os.path.join(mcut_dir, "pachinko_walk", "1")
            s2 = os.path.join(mcut_dir, "pachinko_walk", "2")

            # Valid partition (every slug once) with matching receipts that violates
            # the cost cut: only the cost-cut assertion rejects it.
            write_lines(s1, [slugs[0], slugs[1]])
            write_lines(s2, [slugs[2], slugs[3]])
            r1 = os.path.join(_rdir, "pachinko_walk.mutants-1of2.receipt")
            r2 = os.path.join(_rdir, "pachinko_walk.mutants-2of2.receipt")
            make_receipt(
                r1,
                [(
                    "pachinko_walk.mutants-1of2",
                    [f"mutant {s} pachinko_walk 5 Alpha {fake_sha(s)}" for s in (slugs[0], slugs[1])],
                )],
                seconds=4,
            )
            make_receipt(
                r2,
                [(
                    "pachinko_walk.mutants-2of2",
                    [f"mutant {s} pachinko_walk 5 Alpha {fake_sha(s)}" for s in (slugs[2], slugs[3])],
                )],
                seconds=4,
            )
            bad_pos = run_helper(*args)
            self.assertEqual(bad_pos.returncode, 1)
            self.assertIn("does not match the cost cut", bad_pos.stdout)

            # Foreign slug in a mutant shard cut file disagrees with mutants.expected.
            write_lines(s1, [slugs[0], "qm99-not-in-manifest"])
            write_lines(s2, [slugs[1], slugs[3]])
            bad_foreign = run_helper(*args)
            self.assertEqual(bad_foreign.returncode, 1)
            self.assertIn("is not in the list", bad_foreign.stdout)

    def test_join_refuses_duplicate_altered_and_dropped_mutant(self):
        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_33[:6]},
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

        with tempfile.TemporaryDirectory() as tmp:
            args, rdir, _out, mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_33[:6]},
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

        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, _out, mshards, mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 2)],
                {"pachinko_walk": 2},
                {"pachinko_walk": SAMPLE_SLUGS_33[:6]},
            )
            dropped = mshards[("pachinko_walk", 2)][-1]
            kept = [l for l in read_lines(mfile) if not l.startswith(f"{dropped} ")]
            write_lines(mfile, kept)
            costs_file = args[2]
            kept_costs = [l for l in read_lines(costs_file) if l != f"mutant {dropped} 10"]
            write_lines(costs_file, kept_costs)
            mcut_dir = args[10]
            kept_slugs = [l.split(" ", 1)[0] for l in kept]
            slugs_path = os.path.join(tmp, "mutant-lists", "pachinko_walk")
            write_lines(slugs_path, kept_slugs)
            inst_mcut = os.path.join(mcut_dir, "pachinko_walk")
            for f in os.listdir(inst_mcut):
                os.unlink(os.path.join(inst_mcut, f))
            self.assertEqual(
                run_helper("cut", "--slugs", "--costs", costs_file, slugs_path, "2", inst_mcut).returncode,
                0,
            )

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
                {"pachinko_walk": SAMPLE_SLUGS_33[:6]},
            )
            os.unlink(os.path.join(rdir, "pachinko_walk.pass-2of2.receipt"))
            res = run_helper(*args)
            self.assertEqual(res.returncode, 1)
            self.assertIn("no receipt for pachinko_walk.pass-2of2", res.stdout)

    def test_join_second_instance_without_patches_both_orders(self):
        for instances_spec in (
            [("pachinko_walk", 5, 2), ("pachinko_scratch", 5, 1)],
            [("pachinko_alpha", 5, 1), ("pachinko_walk", 5, 2)],
        ):
            empty_inst = [i for i, _, _ in instances_spec if i != "pachinko_walk"][0]
            with tempfile.TemporaryDirectory() as tmp:
                args, rdir, _out, _mshards, _mfile = self.build_fixture(
                    tmp,
                    instances_spec,
                    {"pachinko_walk": 2},
                    {"pachinko_walk": SAMPLE_SLUGS_33[:4]},
                )
                res = run_helper(*args)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                mshards_file = args[9]
                write_lines(mshards_file, read_lines(mshards_file) + [f"{empty_inst} 1"])
                bad = run_helper(*args)
                self.assertEqual(bad.returncode, 1)
                self.assertIn("more shards than", bad.stdout)

                write_lines(mshards_file, ["pachinko_walk 2"])
                make_receipt(
                    os.path.join(rdir, f"{empty_inst}.mutants-1of1.receipt"),
                    [(f"{empty_inst}.mutants-1of1", [])],
                )
                bad_part = run_helper(*args)
                self.assertEqual(bad_part.returncode, 1)
                self.assertIn(f"{empty_inst}.mutants-1of1", bad_part.stdout)
                self.assertIn("is not a part of", bad_part.stdout)

    def test_join_scopes_unmeasured_mutant_cost_to_its_instance(self):
        # pachinko_walk's unmeasured m-d counts as the dearest mutant row of its own
        # instance (20), never pachinko_other's 500: `cut` and `join` must agree.
        with tempfile.TemporaryDirectory() as tmp:
            args, _rdir, _out, mshards, _mfile = self.build_fixture(
                tmp,
                [("pachinko_walk", 5, 1), ("pachinko_other", 5, 1)],
                {"pachinko_walk": 2, "pachinko_other": 1},
                {"pachinko_walk": ["m-a", "m-b", "m-c", "m-d"], "pachinko_other": ["m-other"]},
                mutant_costs={"m-a": 20, "m-b": 10, "m-c": 10, "m-other": 500},
            )
            self.assertEqual(mshards[("pachinko_walk", 1)], ["m-a", "m-b"])
            self.assertEqual(mshards[("pachinko_walk", 2)], ["m-c", "m-d"])
            res = run_helper(*args)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)


class Gate21UnittestGuardTests(unittest.TestCase):
    """Verifies scripts/check-quint.sh step 4 guards against silent test skips and bad counts."""

    def extract_check_quint_snippet(self):
        with open(CHECK_QUINT, encoding="utf-8") as handle:
            text = handle.read()
        match = re.search(
            r'helper_tests=\$\(TMPDIR="\$\{TMPDIR:-/tmp\}" python -I -B -c \'\n(.*?)\n\'\)',
            text,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "could not locate step 4 python snippet in scripts/check-quint.sh")
        return match.group(1)

    def extract_count_guard(self):
        with open(CHECK_QUINT, encoding="utf-8") as handle:
            text = handle.read()
        match = re.search(
            r"(case \$helper_tests in.*?esac)",
            text,
            re.DOTALL,
        )
        self.assertIsNotNone(match, "could not locate helper_tests count guard in scripts/check-quint.sh")
        return match.group(1)

    def run_gate_snippet(self, files_map):
        snippet = self.extract_check_quint_snippet()
        with tempfile.TemporaryDirectory() as tmp:
            tests_dir = os.path.join(tmp, "scripts", "tests")
            os.makedirs(tests_dir)
            for rel_name, body in files_map.items():
                path = os.path.join(tests_dir, rel_name)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8", newline="\n") as handle:
                    handle.write(body)
            return subprocess.run(
                [sys.executable, "-I", "-B", "-c", snippet],
                cwd=tmp,
                capture_output=True,
                text=True,
                check=False,
            )

    def test_gate21_accepts_passing_and_refuses_skip_xfail_xpass_and_bad_module_name(self):
        passing_body = (
            "import unittest\n"
            "class T(unittest.TestCase):\n"
            "    def test_ok(self):\n"
            "        self.assertTrue(True)\n"
        )
        unrelated_failing_body = (
            "import unittest\n"
            "class Other(unittest.TestCase):\n"
            "    def test_must_not_run_in_gate21(self):\n"
            "        self.fail('check-quint must not run non-Quint helper tests')\n"
        )
        # check-quint runs only test_verify_quint*.py and skips unrelated files such as test_ci_quint_exempt.py.
        ok = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": passing_body,
                "test_ci_quint_exempt.py": unrelated_failing_body,
            }
        )
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertEqual(ok.stdout.strip(), "2")

        # Either required file yielding no test is refused by name.
        empty_ceiling = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": "# empty\n",
                "test_verify_quint_model.py": passing_body,
            }
        )
        self.assertEqual(empty_ceiling.returncode, 1)
        self.assertIn("scripts/tests/test_verify_quint_ceiling.py yielded no test", empty_ceiling.stderr)
        self.assertEqual(empty_ceiling.stdout.strip(), "")

        empty_model = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": "# empty\n",
            }
        )
        self.assertEqual(empty_model.returncode, 1)
        self.assertIn("scripts/tests/test_verify_quint_model.py yielded no test", empty_model.stderr)
        self.assertEqual(empty_model.stdout.strip(), "")

        # A test that discovery finds and the run leaves out does not count.
        unrun_ceiling = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body
                + (
                    "class Unrun(unittest.TestSuite):\n"
                    "    def run(self, result, debug=False):\n"
                    "        return result\n"
                    "def load_tests(loader, tests, pattern):\n"
                    "    return Unrun([T('test_ok')])\n"
                ),
                "test_verify_quint_model.py": passing_body,
            }
        )
        self.assertEqual(unrun_ceiling.returncode, 1)
        self.assertIn("scripts/tests/test_verify_quint_ceiling.py yielded no test", unrun_ceiling.stderr)
        self.assertEqual(unrun_ceiling.stdout.strip(), "")

        skipped = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": (
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    def test_ok(self):\n"
                    "        self.assertTrue(True)\n"
                    "    @unittest.skip('not now')\n"
                    "    def test_skip(self):\n"
                    "        pass\n"
                ),
            }
        )
        self.assertEqual(skipped.returncode, 1)
        self.assertEqual(skipped.stdout.strip(), "")

        xfail = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": (
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    @unittest.expectedFailure\n"
                    "    def test_xfail(self):\n"
                    "        self.fail('expected')\n"
                ),
            }
        )
        self.assertEqual(xfail.returncode, 1)
        self.assertEqual(xfail.stdout.strip(), "")

        xpass = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": (
                    "import unittest\n"
                    "class T(unittest.TestCase):\n"
                    "    @unittest.expectedFailure\n"
                    "    def test_xpass(self):\n"
                    "        pass\n"
                ),
            }
        )
        self.assertEqual(xpass.returncode, 1)
        self.assertEqual(xpass.stdout.strip(), "")

        bad_name = self.run_gate_snippet(
            {
                "test_verify_quint_ceiling.py": passing_body,
                "test_verify_quint_model.py": passing_body,
                "test_verify_quint_bad-name.py": passing_body,
            }
        )
        self.assertEqual(bad_name.returncode, 1)
        self.assertIn("test_verify_quint_bad-name.py", bad_name.stderr)
        self.assertIn("not a Python module name", bad_name.stderr)
        self.assertEqual(bad_name.stdout.strip(), "")

    def test_gate21_count_guard_requires_positive_whole_number(self):
        guard = self.extract_count_guard()
        script = f'fail() {{ printf "FAIL: %s\\n" "$*" >&2; exit 1; }}\nhelper_tests=$1\n{guard}\n'
        for good in ("1", "20", "105"):
            res = subprocess.run(["sh", "-c", script, "sh", good], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 0, f"expected {good!r} accepted: {res.stderr}")
        for bad in ("", "0", "01", "-1", "1\n2", "abc", "1 "):
            res = subprocess.run(["sh", "-c", script, "sh", bad], capture_output=True, text=True, check=False)
            self.assertEqual(res.returncode, 1, f"expected {bad!r} refused")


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


# POSIX sh shim: no interpreter path in the shebang so checkouts whose path
# holds a space work. Fast-paths typecheck and parse without spawning Python
# unless a mid-run mutation hook is armed.
FAKE_JUST_SHIM = """#!/bin/sh
set -eu
if [ "${1:-}" = quint ] && [ "${2:-}" = typecheck ] && [ -z "${FAKE_MUTATE_ON_TYPECHECK:-}" ]; then
    exit 0
fi
if [ "${1:-}" = quint ] && [ "${2:-}" = parse ] && [ -z "${FAKE_MUTATE_ON_PARSE:-}" ]; then
    out=''
    shift 2
    for arg do
        case $arg in
            --out=*) out=${arg#--out=} ;;
        esac
    done
    [ -n "$out" ] || exit 2
    cp -- "$FAKE_AST_JSON" "$out"
    exit 0
fi
exec "$FAKE_PYTHON" -I -B "$FAKE_JUST_PY" "$@"
"""


FAKE_JUST_PY = """import json
import os
import sys

args = sys.argv[1:]
if len(args) < 2 or args[0] != "quint":
    sys.stderr.write(f"fake just: unexpected args {args!r}\\n")
    sys.exit(2)


def fire_once(env_var):
    target = os.environ.get(env_var)
    if not target:
        return None
    marker = os.environ.get("FAKE_HOOK_MARKER", "")
    if marker:
        flag = f"{marker}.{env_var}"
        if os.path.exists(flag):
            return None
        with open(flag, "w", encoding="utf-8") as handle:
            handle.write("done\\n")
    return target


sub = args[1]
if sub == "typecheck":
    target = fire_once("FAKE_MUTATE_ON_TYPECHECK")
    if target:
        with open(target, "r", encoding="utf-8") as handle:
            text = handle.read()
        if text.startswith("# mutant: "):
            first, rest = text.split("\\n", 1)
            text = first + " (edited header)\\n" + rest
        else:
            text = text + "\\n# mutated during typecheck\\n"
        with open(target, "w", encoding="utf-8", newline="\\n") as handle:
            handle.write(text)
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
    target = fire_once("FAKE_MUTATE_ON_PARSE")
    if target:
        note = "# mutated during parse\\n" if target.endswith(".txt") else "// mutated during parse\\n"
        with open(target, "a", encoding="utf-8", newline="\\n") as handle:
            handle.write(note)
    sys.exit(0)

if sub == "verify":
    model_path = args[2]
    main_inst = None
    max_steps = None
    port = None
    observation = None
    invariants = []
    i = 3
    while i < len(args):
        a = args[i]
        if a.startswith("--main="):
            main_inst = a.split("=", 1)[1]
        elif a.startswith("--max-steps="):
            max_steps = a.split("=", 1)[1]
        elif a.startswith("--server-endpoint=localhost:"):
            port = a.split(":", 1)[1]
        elif a.startswith("--observation="):
            observation = a.split("=", 1)[1]
        elif a == "--invariants":
            invariants = args[i + 1:]
            break
        i += 1

    mutated_lines = None
    if os.path.isfile(model_path):
        with open(model_path, "r", encoding="utf-8") as handle:
            content = handle.read()
        mutated_lines = [line for line in content.splitlines() if line.startswith("mutated ")]

    # Log the call FIRST, before any check, so pre-run refusal tests and
    # call-by-call assertions observe every verify invocation unconditionally.
    log_path = os.environ.get("FAKE_VERIFY_LOG")
    if log_path:
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "file": model_path,
                        "main": main_inst,
                        "max_steps": max_steps,
                        "invariants": invariants,
                        "observation": observation,
                        "mutated_lines": mutated_lines,
                    }
                )
                + "\\n"
            )

    expected_bounds = json.loads(os.environ["FAKE_EXPECTED_BOUNDS"])
    if main_inst not in expected_bounds:
        sys.stderr.write(f"fake verify: unexpected --main={main_inst!r}\\n")
        sys.exit(2)
    if max_steps != str(expected_bounds[main_inst]):
        sys.stderr.write(
            f"fake verify: --max-steps={max_steps!r} != expected {expected_bounds[main_inst]!r} for {main_inst}\\n"
        )
        sys.exit(2)
    if mutated_lines is None:
        sys.stderr.write(f"fake verify: model file missing: {model_path}\\n")
        sys.exit(2)

    # The runner's own layout, m/<slug>/quint/pachinko.qnt, and not any "m" above it.
    parts = model_path.split(os.sep)
    is_mutant = parts[-4:-3] == ["m"] and parts[-2:] == ["quint", "pachinko.qnt"]
    if is_mutant:
        slug = os.path.basename(os.path.dirname(os.path.dirname(model_path)))
        if mutated_lines != [f"mutated {slug}"]:
            sys.stderr.write(
                f"fake verify: {model_path} has mutated lines {mutated_lines!r}, expected ['mutated {slug}']\\n"
            )
            sys.exit(2)
    else:
        if mutated_lines:
            sys.stderr.write(f"fake verify: unpatched run received mutated model {model_path}\\n")
            sys.exit(2)

    target = fire_once("FAKE_MUTATE_ON_VERIFY")
    if target:
        with open(target, "a", encoding="utf-8", newline="\\n") as handle:
            handle.write("\\n# mutated during verify\\n")

    add_patch = fire_once("FAKE_ADD_PATCH_ON_VERIFY")
    if add_patch:
        with open(add_patch, "w", encoding="utf-8", newline="\\n") as handle:
            handle.write(os.environ["FAKE_ADD_PATCH_CONTENT"])

    del_target = fire_once("FAKE_DELETE_ON_VERIFY")
    if del_target and os.path.exists(del_target):
        os.unlink(del_target)

    print("No running Apalache server found, launching...")
    print(f"Launching Apalache server on localhost:{port}")
    print("Started Apalache server on pid=12345")
    print(f"The Apalache server is running on port {port}. Press Ctrl-C to stop.")
    if observation is not None:
        print(f"[observed] Observed {observation}, which stopped the run (1ms).")
        sys.exit(0)
    if "Canary" in invariants:
        print(f"State 0: Checking {len(invariants)} state invariants ...")
        print("  \\u274c Canary")
        print("error: found a counterexample")
        print("[violation] Found an issue (1ms).")
        sys.exit(1)
    if is_mutant:
        prop = invariants[0]
        print(f"  \\u274c {prop}")
        print("error: found a counterexample")
        print("[violation] Found an issue (1ms).")
        sys.exit(1)
    print(f"State 0: Checking {len(invariants)} state invariants ...")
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


def read_verify_calls(log_path):
    if not os.path.exists(log_path):
        return []
    with open(log_path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def clear_dir(path):
    for entry in os.listdir(path):
        os.unlink(os.path.join(path, entry))


def reset_hooks(tmp, env):
    for key in (
        "FAKE_MUTATE_ON_PARSE",
        "FAKE_MUTATE_ON_TYPECHECK",
        "FAKE_MUTATE_ON_VERIFY",
        "FAKE_ADD_PATCH_ON_VERIFY",
        "FAKE_ADD_PATCH_CONTENT",
        "FAKE_DELETE_ON_VERIFY",
    ):
        env.pop(key, None)
    for entry in os.listdir(tmp):
        if entry.startswith("hook.marker."):
            os.unlink(os.path.join(tmp, entry))
    log_path = env["FAKE_VERIFY_LOG"]
    if os.path.exists(log_path):
        os.unlink(log_path)


class RunnerHarnessMixin:
    def available_shells(self):
        shells = [sh for sh in ("dash", "bash") if shutil.which(sh)]
        return shells or ["sh"]

    def make_workspace(self, tmp, instances, bounds_map, verify_lines, patch_specs, mutant_costs=None):
        # Put the workspace under a path with a space so the fake just shim is
        # always exercised with spaces in paths (no interpreter path in shebang).
        root = os.path.join(tmp, "work dir")
        os.mkdir(root)
        fakebin = os.path.join(root, "bin")
        os.mkdir(fakebin)
        just_py = os.path.join(fakebin, "just_impl.py")
        with open(just_py, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(FAKE_JUST_PY)
        just_path = os.path.join(fakebin, "just")
        with open(just_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(FAKE_JUST_SHIM)
        os.chmod(just_path, stat.S_IRWXU)
        os.symlink(sys.executable, os.path.join(fakebin, "python"))

        ast_path = os.path.join(root, "ast.json")
        with open(ast_path, "w", encoding="utf-8") as handle:
            json.dump(build_synthetic_ast(instances), handle)

        model_dir = os.path.join(root, "model")
        mutants_dir = os.path.join(model_dir, "mutants")
        os.makedirs(mutants_dir)
        write_lines(os.path.join(model_dir, "pachinko.qnt"), [f"line {i}" for i in range(1, 30)])
        write_lines(os.path.join(model_dir, "verify.txt"), verify_lines)
        write_lines(
            os.path.join(model_dir, "costs.txt"),
            [
                "property effect_StepOne 10",
                "property FiredMatchesGuards 10",
                "property UnansweredStepChangesNothing 10",
                "property Alpha 10",
            ]
            + (
                [f"mutant {slug} 10" for slug, _inst, _prop in patch_specs]
                if mutant_costs is None
                else [f"mutant {slug} {cost}" for slug, cost in sorted(mutant_costs.items())]
            ),
        )
        for idx, (slug, inst, prop) in enumerate(patch_specs):
            p = os.path.join(mutants_dir, f"{slug}.patch")
            with open(p, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(make_patch_text(slug, inst, prop, 1 + idx * 3))

        receipts_dir = os.path.join(root, "receipts")
        os.mkdir(receipts_dir)
        verify_log = os.path.join(root, "verify.log")

        env = os.environ.copy()
        env["PATH"] = fakebin + os.pathsep + env.get("PATH", "")
        env["FAKE_PYTHON"] = sys.executable
        env["FAKE_JUST_PY"] = just_py
        env["FAKE_AST_JSON"] = ast_path
        env["FAKE_EXPECTED_BOUNDS"] = json.dumps(bounds_map)
        env["FAKE_VERIFY_LOG"] = verify_log
        env["FAKE_HOOK_MARKER"] = os.path.join(root, "hook.marker")
        return root, model_dir, receipts_dir, verify_log, env

    def run_runner(self, shell, env, *args):
        return subprocess.run(
            [shell, RUNNER, *args],
            cwd=REPO_ROOT,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    def assert_pre_run_refusal(self, res, verify_log, receipts_dir, *expected_substrings):
        self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
        for text in expected_substrings:
            self.assertIn(text, res.stdout)
        self.assertEqual(read_verify_calls(verify_log), [], "pre-run refusal must make zero verify calls")
        self.assertEqual(os.listdir(receipts_dir), [], "pre-run refusal must leave receipts empty")

    def assert_verify_log_matches(self, calls, expected_calls):
        """Compares the logged verify calls call by call against expected tuples:
        (file_suffix, main_inst, max_steps, mutated_lines, invariants, observation).
        """
        self.assertEqual(len(calls), len(expected_calls), f"got {len(calls)} verify calls, expected {len(expected_calls)}: {calls!r}")
        for idx, (got, want) in enumerate(zip(calls, expected_calls)):
            suffix, want_main, want_steps, want_mutated, want_invs, want_obs = want
            self.assertTrue(
                got["file"].endswith(suffix),
                f"call {idx}: file {got['file']!r} does not end with {suffix!r}",
            )
            self.assertEqual(got["main"], want_main, f"call {idx}: wrong --main")
            self.assertEqual(got["max_steps"], str(want_steps), f"call {idx}: wrong --max-steps")
            self.assertEqual(got["mutated_lines"], want_mutated, f"call {idx}: wrong patched copy contents")
            self.assertEqual(got["invariants"], want_invs, f"call {idx}: wrong invariants")
            self.assertEqual(got["observation"], want_obs, f"call {idx}: wrong observation")


class RunnerMutantShardTests(RunnerHarnessMixin, unittest.TestCase):
    def test_runner_parts_join_and_whole_across_shells(self):
        # Use another instance name (pachinko_alt) and a bound other than 5 (3),
        # with 2 pass shards and 2 mutant shards, and run --whole under every shell.
        inst = "pachinko_alt"
        bound = 3
        patches = [
            ("qm01-first", inst, "Alpha"),
            ("qm02-second", inst, "Alpha"),
            ("qm03-third", inst, "Alpha"),
        ]
        all_props = ["effect_StepOne", "FiredMatchesGuards", "UnansweredStepChangesNothing", "Alpha"]
        shard1_props = ["effect_StepOne", "UnansweredStepChangesNothing"]
        shard2_props = ["FiredMatchesGuards", "Alpha"]
        shells = self.available_shells()
        sh_a = shells[0]
        sh_b = shells[-1]

        with tempfile.TemporaryDirectory() as tmp:
            # A directory named "m" above the workspace must not read as a mutant's copy.
            above = os.path.join(tmp, "m", "t")
            os.makedirs(above)
            root, model_dir, receipts_dir, verify_log, env = self.make_workspace(
                above,
                [inst],
                {inst: bound},
                [f"{inst} max-steps={bound}", f"{inst} pass-shards=2", f"{inst} mutant-shards=2"],
                patches,
            )
            expected_whole_calls = [
                ("model/pachinko.qnt", inst, bound, [], all_props + ["Canary"], None),
                ("model/pachinko.qnt", inst, bound, [], shard1_props, None),
                ("model/pachinko.qnt", inst, bound, [], shard2_props, None),
                ("model/pachinko.qnt", inst, bound, [], [], "witness_StepOne"),
                ("m/qm01-first/quint/pachinko.qnt", inst, bound, ["mutated qm01-first"], ["Alpha"], None),
                ("m/qm03-third/quint/pachinko.qnt", inst, bound, ["mutated qm03-third"], ["Alpha"], None),
                ("m/qm02-second/quint/pachinko.qnt", inst, bound, ["mutated qm02-second"], ["Alpha"], None),
            ]
            # Whole mode under EACH available shell: 1 canary + 2 pass + 1 witness + 3 mutants = 7 runs
            for shell in shells:
                reset_hooks(root, env)
                whole = self.run_runner(shell, env, "--whole", model_dir)
                self.assertEqual(whole.returncode, 0, whole.stdout + whole.stderr)
                self.assertIn("7 runs, 1 receipt", whole.stdout)
                caught = [
                    line.split(": caught by ", 1)[0].replace("verify-quint: ", "")
                    for line in whole.stdout.splitlines()
                    if ": caught by " in line
                ]
                self.assertEqual(caught, ["qm01-first", "qm03-third", "qm02-second"])
                self.assert_verify_log_matches(read_verify_calls(verify_log), expected_whole_calls)

            # Parts (2 pass shards + witnesses + 2 mutant shards) across shells, then --join:
            # 2*(1+1) + 1 + 3 = 8 runs, 5 receipts
            reset_hooks(root, env)
            for shell, part in (
                (sh_a, f"{inst}.pass-1of2"),
                (sh_b, f"{inst}.pass-2of2"),
                (sh_a, f"{inst}.witnesses"),
                (sh_a, f"{inst}.mutants-1of2"),
                (sh_b, f"{inst}.mutants-2of2"),
            ):
                res = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            expected_parts_calls = [
                ("model/pachinko.qnt", inst, bound, [], all_props + ["Canary"], None),
                ("model/pachinko.qnt", inst, bound, [], shard1_props, None),
                ("model/pachinko.qnt", inst, bound, [], all_props + ["Canary"], None),
                ("model/pachinko.qnt", inst, bound, [], shard2_props, None),
                ("model/pachinko.qnt", inst, bound, [], [], "witness_StepOne"),
                ("m/qm01-first/quint/pachinko.qnt", inst, bound, ["mutated qm01-first"], ["Alpha"], None),
                ("m/qm03-third/quint/pachinko.qnt", inst, bound, ["mutated qm03-third"], ["Alpha"], None),
                ("m/qm02-second/quint/pachinko.qnt", inst, bound, ["mutated qm02-second"], ["Alpha"], None),
            ]
            self.assert_verify_log_matches(read_verify_calls(verify_log), expected_parts_calls)

            joined = self.run_runner(sh_b, env, "--join", receipts_dir, model_dir)
            self.assertEqual(joined.returncode, 0, joined.stdout + joined.stderr)
            self.assertIn("8 runs, 5 receipts", joined.stdout)

    def test_runner_second_instance_without_patches_and_default_1of1(self):
        # Review finding (a): dispatch counts patches of requested instance, not the loop's last,
        # and explicit mutant-shards for a patchless instance fails in BOTH instance orders.
        patches = [("qm01-first", "pachinko_walk", "Alpha")]
        shells = self.available_shells()
        for idx, instances in enumerate((
            ["pachinko_walk", "pachinko_scratch"],
            ["pachinko_alpha", "pachinko_walk"],
        )):
            empty_inst = [i for i in instances if i != "pachinko_walk"][0]
            shell = shells[idx % len(shells)]
            with tempfile.TemporaryDirectory() as tmp:
                root, model_dir, receipts_dir, verify_log, env = self.make_workspace(
                    tmp,
                    instances,
                    {inst: (5 if inst == "pachinko_walk" else 4) for inst in instances},
                    [f"{inst} max-steps={5 if inst == 'pachinko_walk' else 4}" for inst in instances],
                    patches,
                )
                ok = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of1", receipts_dir, model_dir)
                self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
                self.assertIn("1 runs; a receipt, not a verdict", ok.stdout)
                self.assert_verify_log_matches(
                    read_verify_calls(verify_log),
                    [("m/qm01-first/quint/pachinko.qnt", "pachinko_walk", 5, ["mutated qm01-first"], ["Alpha"], None)],
                )

                clear_dir(receipts_dir)
                reset_hooks(root, env)
                bad = self.run_runner(shell, env, "--part", f"{empty_inst}.mutants-1of1", receipts_dir, model_dir)
                self.assert_pre_run_refusal(bad, verify_log, receipts_dir, "is not a part of")

                verify_txt = os.path.join(model_dir, "verify.txt")
                write_lines(verify_txt, read_lines(verify_txt) + [f"{empty_inst} mutant-shards=1"])
                reset_hooks(root, env)
                bad_cfg = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
                self.assert_pre_run_refusal(bad_cfg, verify_log, receipts_dir, "more shards than")

    def test_runner_mutant_shards_validation_and_per_shard_checks(self):
        patches = [
            ("qm01-first", "pachinko_walk", "Alpha"),
            ("qm02-second", "pachinko_walk", "Alpha"),
        ]
        shell = self.available_shells()[0]
        with tempfile.TemporaryDirectory() as tmp:
            root, model_dir, receipts_dir, verify_log, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                {"pachinko_walk": 5},
                ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"],
                patches,
            )
            verify_txt = os.path.join(model_dir, "verify.txt")
            p2 = os.path.join(model_dir, "mutants", "qm02-second.patch")
            good_p2 = make_patch_text("qm02-second", "pachinko_walk", "Alpha", 4)

            for lines, mode_args, expected in (
                (["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=0"], ("--join", receipts_dir, model_dir), "count of 0 mutant shards"),
                (["pachinko_walk max-steps=5", "pachinko_other mutant-shards=1"], ("--join", receipts_dir, model_dir), "which the model does not have"),
                (["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=1", "pachinko_walk mutant-shards=2"], ("--join", receipts_dir, model_dir), "second count of mutant shards"),
                (["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=3"], ("--part", "pachinko_walk.mutants-1of3", receipts_dir, model_dir), "more shards than"),
            ):
                write_lines(verify_txt, lines)
                reset_hooks(root, env)
                res = self.run_runner(shell, env, *mode_args)
                self.assert_pre_run_refusal(res, verify_log, receipts_dir, expected)

            write_lines(verify_txt, ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"])
            for bad_part in (
                "pachinko_walk.mutants-1of1",
                "pachinko_walk.mutants-3of2",
                "pachinko_walk.mutants-0of2",
            ):
                reset_hooks(root, env)
                res = self.run_runner(shell, env, "--part", bad_part, receipts_dir, model_dir)
                self.assert_pre_run_refusal(res, verify_log, receipts_dir, "is not a part of")

            with open(p2, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    "# mutant: broken\n# instance: pachinko_walk\n# property: Alpha\n"
                    "--- a/quint/pachinko.qnt\n+++ b/quint/pachinko.qnt\n"
                    "@@ -1,3 +1,3 @@\n line 1\n-does not exist\n+nope\n line 3\n"
                )
            reset_hooks(root, env)
            ok1 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(ok1.returncode, 0, ok1.stdout + ok1.stderr)
            self.assert_verify_log_matches(
                read_verify_calls(verify_log),
                [("m/qm01-first/quint/pachinko.qnt", "pachinko_walk", 5, ["mutated qm01-first"], ["Alpha"], None)],
            )

            clear_dir(receipts_dir)
            reset_hooks(root, env)
            fail2 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-2of2", receipts_dir, model_dir)
            self.assert_pre_run_refusal(fail2, verify_log, receipts_dir, "does not apply")

            reset_hooks(root, env)
            fail_whole = self.run_runner(shell, env, "--whole", model_dir)
            self.assert_pre_run_refusal(fail_whole, verify_log, receipts_dir, "does not apply")

            with open(p2, "w", encoding="utf-8", newline="\n") as handle:
                handle.write("# owner: nobody\n" + good_p2)
            for part_name in ("pachinko_walk.mutants-1of2", "pachinko_walk.mutants-2of2"):
                reset_hooks(root, env)
                bad_hdr = self.run_runner(shell, env, "--part", part_name, receipts_dir, model_dir)
                self.assert_pre_run_refusal(bad_hdr, verify_log, receipts_dir, "is of a kind this recipe does not know")

            with open(p2, "wb") as handle:
                handle.write(good_p2.encode("utf-8") + b"\x00")
            reset_hooks(root, env)
            nul1 = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assert_pre_run_refusal(nul1, verify_log, receipts_dir, "holds a NUL byte")

    def test_runner_runs_the_mutant_cost_cut_not_positions(self):
        # Skewed costs, so the cost cut (qm03-third alone, then qm01-first and
        # qm02-second) differs from a cut by position (qm01-first and qm03-third,
        # then qm02-second): each mutants part, the whole run and the join run the
        # helper's cut, never the roster by position.
        inst = "pachinko_walk"
        patches = [
            ("qm01-first", inst, "Alpha"),
            ("qm02-second", inst, "Alpha"),
            ("qm03-third", inst, "Alpha"),
        ]
        shell = self.available_shells()[0]

        def mutant_call(slug):
            return (f"m/{slug}/quint/pachinko.qnt", inst, 5, [f"mutated {slug}"], ["Alpha"], None)

        with tempfile.TemporaryDirectory() as tmp:
            root, model_dir, receipts_dir, verify_log, env = self.make_workspace(
                tmp,
                [inst],
                {inst: 5},
                [f"{inst} max-steps=5", f"{inst} mutant-shards=2"],
                patches,
                mutant_costs={"qm01-first": 10, "qm02-second": 10, "qm03-third": 30},
            )
            for part, slugs in (
                (f"{inst}.mutants-1of2", ["qm03-third"]),
                (f"{inst}.mutants-2of2", ["qm01-first", "qm02-second"]),
            ):
                reset_hooks(root, env)
                res = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
                self.assertIn(f"{len(slugs)} runs; a receipt, not a verdict", res.stdout)
                self.assert_verify_log_matches(
                    read_verify_calls(verify_log), [mutant_call(slug) for slug in slugs]
                )
            for part in (f"{inst}.pass-1of1", f"{inst}.witnesses"):
                reset_hooks(root, env)
                res = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            reset_hooks(root, env)
            joined = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
            self.assertEqual(joined.returncode, 0, joined.stdout + joined.stderr)

            reset_hooks(root, env)
            whole = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(whole.returncode, 0, whole.stdout + whole.stderr)
            self.assert_verify_log_matches(
                read_verify_calls(verify_log)[-3:],
                [mutant_call("qm03-third"), mutant_call("qm01-first"), mutant_call("qm02-second")],
            )


class DigestRecheckTests(RunnerHarnessMixin, unittest.TestCase):
    def test_check_digests_passes_and_fails_on_changed_or_missing_fixed_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = {
                "model": os.path.join(tmp, "pachinko.qnt"),
                "bounds": os.path.join(tmp, "verify.txt"),
                "costs": os.path.join(tmp, "costs.txt"),
                "runner": os.path.join(tmp, "verify-quint.sh"),
                "helper": os.path.join(tmp, "verify-quint-model.py"),
            }
            for key, path in paths.items():
                write_lines(path, [f"initial {key}"])
            digests = os.path.join(tmp, "digests")
            pair_args = [
                "model", paths["model"],
                "bounds", paths["bounds"],
                "costs", paths["costs"],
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

            write_lines(p2, ["patch two changed"])
            still_ok = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(still_ok.returncode, 0, still_ok.stdout + still_ok.stderr)

            write_lines(p1, ["patch one changed"])
            bad = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(bad.returncode, 1)
            self.assertIn(p1, bad.stdout)
            self.assertIn("changed while the recipe ran", bad.stdout)

            os.unlink(p1)
            missing = run_helper("check-patch-digests", mutants_dir, shard1_slugs, expected)
            self.assertEqual(missing.returncode, 1)
            self.assertIn(p1, missing.stdout)
            self.assertIn("changed while the recipe ran", missing.stdout)

    def test_runner_refuses_mid_run_change_and_writes_no_receipt(self):
        shell = self.available_shells()[0]
        patches = [
            ("qm01-first", "pachinko_walk", "Alpha"),
            ("qm02-second", "pachinko_walk", "Alpha"),
        ]
        good_model = [f"line {i}" for i in range(1, 30)]
        good_verify = ["pachinko_walk max-steps=5", "pachinko_walk mutant-shards=2"]
        good_p1 = make_patch_text("qm01-first", "pachinko_walk", "Alpha", 1)
        good_p2 = make_patch_text("qm02-second", "pachinko_walk", "Alpha", 4)
        extra_patch_text = make_patch_text("qm03-added", "pachinko_walk", "Alpha", 7)

        with tempfile.TemporaryDirectory() as tmp:
            root, model_dir, receipts_dir, _verify_log, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                {"pachinko_walk": 5},
                good_verify,
                patches,
            )
            model_path = os.path.join(model_dir, "pachinko.qnt")
            verify_txt = os.path.join(model_dir, "verify.txt")
            p1 = os.path.join(model_dir, "mutants", "qm01-first.patch")
            p2 = os.path.join(model_dir, "mutants", "qm02-second.patch")
            p3 = os.path.join(model_dir, "mutants", "qm03-added.patch")

            # 1. Model edited during `quint parse` in --part pass-1of1.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_PARSE"] = model_path
            res = self.run_runner(shell, env, "--part", "pachinko_walk.pass-1of1", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("pachinko.qnt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            write_lines(model_path, good_model)

            # 2. Model edited during `verify` in --part pass-1of1.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = model_path
            res = self.run_runner(shell, env, "--part", "pachinko_walk.pass-1of1", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("pachinko.qnt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            write_lines(model_path, good_model)

            # 3. Owned patch header edited during `typecheck` in --part mutants-1of2.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_TYPECHECK"] = p1
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm01-first.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            with open(p1, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(good_p1)

            # 4. Owned patch edited or deleted during `verify` in --part mutants-1of2.
            # Deleting p1 must name qm01-first.patch (proving patch digests run before
            # the mutants/ listing, which is read last).
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = p1
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm01-first.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            with open(p1, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(good_p1)

            reset_hooks(root, env)
            env["FAKE_DELETE_ON_VERIFY"] = p1
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm01-first.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            with open(p1, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(good_p1)

            # 5. Other shard's patch edited during `verify` in --part mutants-1of2: succeeds.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = p2
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
            self.assertEqual(os.listdir(receipts_dir), ["pachinko_walk.mutants-1of2.receipt"])
            with open(p2, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(good_p2)

            # 6. Patch added during `verify` in --part mutants-1of2 (fresh receipts dir): refused naming mutants/.
            clear_dir(receipts_dir)
            reset_hooks(root, env)
            env["FAKE_ADD_PATCH_ON_VERIFY"] = p3
            env["FAKE_ADD_PATCH_CONTENT"] = extra_patch_text
            res = self.run_runner(shell, env, "--part", "pachinko_walk.mutants-1of2", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn(os.path.join(model_dir, "mutants"), res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            os.unlink(p3)

            # 7. Standalone --join with model edited during `quint parse`: must exit 1 with no `verified in` line.
            for part in (
                "pachinko_walk.pass-1of1",
                "pachinko_walk.witnesses",
                "pachinko_walk.mutants-1of2",
                "pachinko_walk.mutants-2of2",
            ):
                reset_hooks(root, env)
                ok_part = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                self.assertEqual(ok_part.returncode, 0, ok_part.stdout + ok_part.stderr)
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_PARSE"] = model_path
            bad_join = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
            self.assertEqual(bad_join.returncode, 1)
            self.assertIn("pachinko.qnt", bad_join.stdout)
            self.assertIn("changed while the recipe ran", bad_join.stdout)
            self.assertNotIn("verified in", bad_join.stdout)
            write_lines(model_path, good_model)

            # 8. Whole mode with BOTH patches: verify.txt edit, second-patch edit, and added patch each fail.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = verify_txt
            res = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("verify.txt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertNotIn("verified in", res.stdout)
            write_lines(verify_txt, good_verify)

            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = p2
            res = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("qm02-second.patch", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertNotIn("verified in", res.stdout)
            with open(p2, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(good_p2)

            reset_hooks(root, env)
            env["FAKE_ADD_PATCH_ON_VERIFY"] = p3
            env["FAKE_ADD_PATCH_CONTENT"] = extra_patch_text
            res = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn(os.path.join(model_dir, "mutants"), res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertNotIn("verified in", res.stdout)

    def test_runner_refuses_mid_run_property_costs_change(self):
        shell = self.available_shells()[0]
        patches = [("qm01-first", "pachinko_walk", "Alpha")]
        good_costs = [
            "property effect_StepOne 10",
            "property FiredMatchesGuards 10",
            "property UnansweredStepChangesNothing 10",
            "property Alpha 10",
            "mutant qm01-first 10",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            root, model_dir, receipts_dir, _verify_log, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                {"pachinko_walk": 5},
                ["pachinko_walk max-steps=5"],
                patches,
            )
            costs_path = os.path.join(model_dir, "costs.txt")

            # 1. costs.txt edited during `quint parse` (after early digest, before cut --costs) in --part.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_PARSE"] = costs_path
            res = self.run_runner(shell, env, "--part", "pachinko_walk.pass-1of1", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("costs.txt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            write_lines(costs_path, good_costs)

            # 2. costs.txt edited during `verify` in --part.
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_VERIFY"] = costs_path
            res = self.run_runner(shell, env, "--part", "pachinko_walk.pass-1of1", receipts_dir, model_dir)
            self.assertEqual(res.returncode, 1)
            self.assertIn("costs.txt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertEqual(os.listdir(receipts_dir), [])
            write_lines(costs_path, good_costs)

            # 3. Standalone --join with costs.txt edited during `quint parse`: no `verified in`.
            for part in (
                "pachinko_walk.pass-1of1",
                "pachinko_walk.witnesses",
                "pachinko_walk.mutants-1of1",
            ):
                reset_hooks(root, env)
                ok_part = self.run_runner(shell, env, "--part", part, receipts_dir, model_dir)
                self.assertEqual(ok_part.returncode, 0, ok_part.stdout + ok_part.stderr)
            reset_hooks(root, env)
            env["FAKE_MUTATE_ON_PARSE"] = costs_path
            bad_join = self.run_runner(shell, env, "--join", receipts_dir, model_dir)
            self.assertEqual(bad_join.returncode, 1)
            self.assertIn("costs.txt", bad_join.stdout)
            self.assertIn("changed while the recipe ran", bad_join.stdout)
            self.assertNotIn("verified in", bad_join.stdout)
            write_lines(costs_path, good_costs)

            # 4. --whole with costs.txt edited during `verify`: no `verified in`, and
            # whole.receipt never written. That receipt goes with the runner's temporary
            # directory, so a `python` that logs its arguments shows the helper calls made.
            reset_hooks(root, env)
            python_path = os.path.join(root, "bin", "python")
            os.unlink(python_path)
            with open(python_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write('#!/bin/sh\nprintf "%s\\n" "$*" >>"$FAKE_PYTHON_LOG"\nexec "$FAKE_PYTHON" "$@"\n')
            os.chmod(python_path, stat.S_IRWXU)
            env["FAKE_PYTHON_LOG"] = os.path.join(root, "python.log")
            env["FAKE_MUTATE_ON_VERIFY"] = costs_path
            bad_whole = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(bad_whole.returncode, 1)
            self.assertIn("costs.txt", bad_whole.stdout)
            self.assertIn("changed while the recipe ran", bad_whole.stdout)
            self.assertNotIn("verified in", bad_whole.stdout)
            with open(env["FAKE_PYTHON_LOG"], encoding="utf-8") as handle:
                helper_calls = handle.read()
            self.assertIn(" check-digests ", helper_calls)
            self.assertNotIn(" write-receipt ", helper_calls)

    def test_runner_whole_rechecks_inputs_after_its_receipt(self):
        # A comment appended to costs.txt once whole.receipt is written leaves every
        # cut unchanged, so only the recheck before the verdict can see it.
        shell = self.available_shells()[0]
        with tempfile.TemporaryDirectory() as tmp:
            root, model_dir, _receipts_dir, _verify_log, env = self.make_workspace(
                tmp,
                ["pachinko_walk"],
                {"pachinko_walk": 5},
                ["pachinko_walk max-steps=5"],
                [("qm01-first", "pachinko_walk", "Alpha")],
            )
            python_path = os.path.join(root, "bin", "python")
            os.unlink(python_path)
            with open(python_path, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    '#!/bin/sh\n'
                    '"$FAKE_PYTHON" "$@"\n'
                    'st=$?\n'
                    'case " $* " in *" write-receipt "*) printf "# late\\n" >>"$FAKE_LATE_EDIT" ;; esac\n'
                    'exit "$st"\n'
                )
            os.chmod(python_path, stat.S_IRWXU)
            env["FAKE_LATE_EDIT"] = os.path.join(model_dir, "costs.txt")
            res = self.run_runner(shell, env, "--whole", model_dir)
            self.assertEqual(res.returncode, 1, res.stdout + res.stderr)
            self.assertIn("costs.txt", res.stdout)
            self.assertIn("changed while the recipe ran", res.stdout)
            self.assertNotIn("verified in", res.stdout)


if __name__ == "__main__":
    unittest.main()
