"""Cycles through a pocket, and the garbage collector."""

import gc
import sys
from typing import Any

import libpachinko as lp
import pytest


@pytest.mark.parametrize("through", ["pocket", "native object"])
@pytest.mark.parametrize("stored_as", ["queued", "held", "deferred", "note"])
def test_a_pocket_that_its_own_record_refers_to_is_collected(stored_as: str, through: str) -> None:
    # A weak reference dies before its cycle is broken. This counts what the cycle still holds.
    marker = object()
    free = sys.getrefcount(marker)
    created = lp.Pocket.create("pocket", next_number=0, record_key="k", rank=1, payload=None)
    pocket: lp.Pocket[Any] = created.pocket
    # Python gives out the native object behind a pocket, so a cycle can pass the pocket by.
    [native] = [it for it in gc.get_referents(pocket) if it is not lp.Pocket]
    cycle: Any = (pocket if through == "pocket" else native, marker)
    match stored_as:
        case "queued" | "held":
            pocket.publish("k", rank=2, next_number=2, payload=cycle)
        case "deferred":
            pocket.pull(1)
            pocket.publish("k", rank=2, next_number=2, payload=cycle)
        case _:
            pocket.pull(1)
            pocket.nack("k", note=cycle)
    if stored_as == "held":
        pocket.pull(1)
    del created, pocket, native, cycle
    assert sys.getrefcount(marker) == free + 1
    gc.collect()
    assert sys.getrefcount(marker) == free
