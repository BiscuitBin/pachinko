from __future__ import annotations

from pathlib import Path
import os, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[2]
STAND_IN = ROOT / "scripts/gleam-tools/rebar3"
ERLANG = ROOT / ".pixi/envs/default/bin"
CONFIG = "{erl_opts, [warnings_as_errors, debug_info]}.\n{deps, []}.\n"


class Rebar3StandInTest(unittest.TestCase):
    def build(self, name: str = "hpack", version: str = "0.3.0", config: str = CONFIG) -> tuple[int, str, bool]:
        """Builds a package with one module, as Gleam would. Returns the exit
        status, standard error, and whether a compiled module came out."""
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            (package / "src").mkdir()
            (package / "src" / f"{name}.app.src").write_text(
                f'{{application, {name}, [{{vsn, "{version}"}}]}}.\n'
            )
            (package / "src/one.erl").write_text("-module(one).\n")
            (package / "rebar.config").write_text(config)
            result = subprocess.run(
                [str(STAND_IN), "bare", "compile", "--paths", "../*/ebin"],
                cwd=package,
                env={
                    **os.environ,
                    "PATH": f"{ERLANG}:{os.environ['PATH']}",
                    "REBAR_BARE_COMPILER_OUTPUT_DIR": directory,
                },
                capture_output=True,
                text=True,
            )
            return result.returncode, result.stderr, (package / "ebin/one.beam").exists()

    def test_builds_hpack_erl_and_refuses_all_else(self) -> None:
        self.assertEqual(self.build(), (0, "", True))
        refused = {
            "another package": self.build(name="other"),
            "another version": self.build(version="0.3.1"),
            "a dependency": self.build(config=CONFIG.replace("[]}", "[other]}")),
            "an unknown option": self.build(config=CONFIG + "{plugins, [other]}.\n"),
        }
        for what, (status, errors, built) in refused.items():
            with self.subTest(what=what):
                self.assertEqual((status, built), (1, False))
                self.assertIn("stand-in", errors)


if __name__ == "__main__":
    unittest.main()
