"""Callback fixtures used by the publish, release, and block-exit tests."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import record_queue as rq


class Stop(BaseException):
    """A non-`Exception` stop signal."""


@dataclass(frozen=True)
class FrozenStop(BaseException):
    """A stop that refuses attribute writes such as `__notes__`."""


def scripted(
    seen: list[rq.Shed[str]], errors: Sequence[BaseException | None]
) -> Callable[[rq.Shed[str]], None]:
    """Return an `on_shed` that adds each version to `seen` and raises the error in its place."""

    def on_shed(shed: rq.Shed[str]) -> None:
        seen.append(shed)
        error = errors[len(seen) - 1]
        if error is not None:
            raise error

    return on_shed
