"""The test launcher (O45): the same service, whose board the tests can stop and kill.

The launcher is `gleam/test/pachinko/launcher.gleam`, never part of `gleam/src/`. It starts
the unmodified service with the flags it is given, as `pachinko serve` does, and prints the
same `listening on` line. Then it obeys one word for each line on standard input, and
answers each with `done <word>` on standard output once it has taken effect:

| Word | Effect |
| --- | --- |
| `suspend` | The board reads no further message. What is sent to it waits |
| `resume` | The board reads again |
| `hold` | The board supervisor stands still, so a board that is killed stays down |
| `go` | The supervisor goes on |
| `crash` | The live board is killed, suspended or not |
"""

from program import ANY_PORT, ROOT, Program, Service

# What `gleam build` makes of `gleam/src/` and `gleam/test/`. Erlang runs in the process
# that is started here: the script of the service keeps standard input for itself. The
# flags are those of scripts/run_gleam_serve.sh.
BUILT = ROOT / "gleam" / "build" / "dev" / "erlang"
ANSWER_S = 10.0


class Launched(Service):
    """A service started by the test launcher."""

    def tell(self, word: str) -> None:
        """Send one word and wait until it has taken effect."""
        before = len(self.program.stdout.lines)
        self.program.write(word)
        if self.program.stdout.find(lambda line: line == f"done {word}", ANSWER_S, before) is None:
            raise AssertionError(f"the launcher did not answer {word!r}\n{self.program.log()}")


def launch(*flags: str) -> Launched:
    """Start the service through the launcher and wait until it is ready."""
    log = "[{handler, default, logger_std_h, #{config => #{type => standard_error}}}]"
    words = [str(ROOT / ".pixi" / "envs" / "default" / "bin" / "erl")]
    words += ["+C", "multi_time_warp", "-noinput", "-boot", "no_dot_erlang"]
    words += ["-env", "ERL_CRASH_DUMP_SECONDS", "0", "-kernel", "logger", log]
    words += ["-pa", *map(str, sorted(BUILT.glob("*/ebin")))]
    words += ["-eval", "pachinko@@main:run(pachinko@launcher)", "-extra", "serve"]
    return Launched(Program([*words, *ANY_PORT, *flags], controlled=True))
