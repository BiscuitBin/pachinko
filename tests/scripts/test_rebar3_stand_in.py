from __future__ import annotations

from pathlib import Path
import os, subprocess, tempfile, unittest

ROOT = Path(__file__).resolve().parents[2]
STAND_IN = ROOT / "scripts/gleam-tools/rebar3"
ERLANG = ROOT / ".pixi/envs/default/bin"
CONFIG = '{deps, [{cowlib, ".*", x}, {ranch, ".*", x}]}.\n{erl_opts, [debug_info, warn_shadow_vars]}.\n'


class Rebar3StandInTest(unittest.TestCase):
    def build(self, name: str = "cowboy", version: str = "2.23.0", config: str = CONFIG) -> tuple[int, str, bool]:
        """Builds a package with one module, as Gleam would. Returns the exit
        status, standard error, and whether a compiled module came out."""
        with tempfile.TemporaryDirectory() as directory:
            package = Path(directory)
            for folder in ("src", "ebin"):
                (package / folder).mkdir()
            (package / "ebin" / f"{name}.app").write_text(f'{{application, {name}, [{{vsn, "{version}"}}]}}.\n')
            (package / "src/one.erl").write_text("-module(one).\n")
            if config:
                (package / "rebar.config").write_text(config)
            result = subprocess.run(
                [str(STAND_IN), "bare", "compile", "--paths", "../*/ebin"],
                cwd=package,
                env={**os.environ, "PATH": f"{ERLANG}:{os.environ['PATH']}"},
                capture_output=True,
                text=True,
            )
            return result.returncode, result.stderr, (package / "ebin/one.beam").exists()

    def test_builds_the_three_packages(self) -> None:
        self.assertEqual(self.build(), (0, "", True))
        self.assertEqual(self.build("ranch", "2.5.0", ""), (0, "", True))
        self.assertEqual(self.build("cowlib", "2.24.0", ""), (0, "", True))

    def test_refuses_all_else(self) -> None:
        refused = {
            "another package": self.build("other"),
            "another version": self.build(version="2.23.1"),
            "another dependency": self.build(config='{deps, [{other, ".*", x}]}.\n'),
            "another compiler option": self.build(config="{erl_opts, [{parse_transform, other}]}.\n"),
            "another pair": self.build(config=CONFIG + "{plugins, [other]}.\n"),
            "a term that is no pair": self.build(config=CONFIG + "{provider_hooks, pre, [other]}.\n"),
        }
        for what, (status, errors, built) in refused.items():
            with self.subTest(what=what):
                self.assertEqual((status, built), (1, False))
                self.assertIn("stand-in", errors)


if __name__ == "__main__":
    unittest.main()
