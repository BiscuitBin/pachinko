"""The test launcher (O45): the same service, whose board the tests can stop and kill.

The launcher is a program under `gleam/test/`, never part of `gleam/src/`. It starts the
unmodified service with the flags it is given, as `pachinko serve` does, and prints the
same `listening on` line. Then it obeys one word for each line on standard input, and
answers each with `done <word>` on standard output once it has taken effect:

| Word | Effect |
| --- | --- |
| `suspend` | The board reads no further message. What is sent to it waits |
| `resume` | The board reads again |
| `hold` | The next restart of the board waits at a barrier. A killed board stays down |
| `go` | The barrier opens |
| `crash` | The live board is killed, suspended or not |
"""

from program import ANY_PORT, LAUNCHER, Program, Service, command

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
    return Launched(Program([*command(LAUNCHER), *ANY_PORT, *flags], controlled=True))
