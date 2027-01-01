"""Queues to start from, and ways to interrupt a call."""

import sys
from collections.abc import Callable
from itertools import count

import record_queue as rq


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
    raise InterruptedError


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
