"""Queues to start from, callback fixtures, and ways to interrupt a call."""

import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from functools import partial
from itertools import count

import pytest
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


def leave(block: type[BaseException] | None, held: rq.HeldSet[str]) -> None:
    """Leave a `with` block over `held`, which raises a `block`; let only other errors out."""
    error = block() if block is not None else None
    try:
        with held:
            if error is not None:
                raise error
    except BaseException as caught:
        if caught is not error:
            raise


# A release, and a `with` exit for each way that its block can end.
each_end = pytest.mark.parametrize(
    "end", [rq.HeldSet.release, *(partial(leave, block) for block in (None, LookupError, Stop))]
)


def queue(*keys: str) -> rq.RecordQueue[str]:
    q: rq.RecordQueue[str] = rq.RecordQueue()
    for key in keys:
        q.publish(key, rank=1, payload=key)
    return q


def nested(call: Callable[[], object], depth: int) -> None:
    if depth == 0:
        call()
    else:
        nested(call, depth - 1)


def interrupt() -> None:
    raise RecursionError


def runs_during(call: Callable[[], object], handler: Callable[[], object], moment: int) -> bool:
    """Call `call`, and run `handler` at its numbered function call or return, if it has one.

    Each is a moment at which a signal handler or a finalizer could run.
    """
    moments = count()
    ran = False

    def profile(_frame: object, _event: str, function: object) -> None:
        nonlocal ran
        if function is not sys.setprofile and next(moments) == moment:
            ran = True
            handler()

    sys.setprofile(profile)
    try:
        call()
    finally:
        sys.setprofile(None)
    return ran
