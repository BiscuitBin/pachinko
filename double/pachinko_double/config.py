"""`Config`: the specification's five settings, with its defaults.

Durations are whole milliseconds (spec note N01). `StartDeployment` requires the
five configuration bounds before creating a `Queue`, and `StartRefusals` refuses
a config that breaks any of them with `ConfigRefused` naming every broken bound
in the module's declared order. `Config` enforces the same five bounds when it
is made so no invalid `Config` can be built, and `start.START` checks them again
when starting a deployment; the invariant checker reads the same five bounds
from every snapshot.

Every field is a whole number (`model.is_whole_int`). Any other value, such as
`1.5`, `2.0`, `True` or `None`, breaks its field's bound and is never converted,
and the refusal's message names the field and the value too (spec note N09).
"""

from dataclasses import dataclass
from typing import Protocol

from .model import HOUR, MINUTE, Duration, is_whole_int
from .refusals import ConfigRefused


class _ConfigBounds(Protocol):
    lease_ttl: Duration
    max_consecutive_expiries: int
    max_pull_batch: int
    superseded_ttl: Duration
    dead_letter_ttl: Duration


# Each bound's invariant, its field and the least value it admits, in the
# specification's declared order.
_BOUNDS = (
    ("ExpiryLimitPositive", "max_consecutive_expiries", 1),
    ("PullBatchPositive", "max_pull_batch", 1),
    ("LeaseTtlNonNegative", "lease_ttl", 0),
    ("SupersededTtlNonNegative", "superseded_ttl", 0),
    ("DeadLetterTtlNonNegative", "dead_letter_ttl", 0),
)


def broken_bounds(values: _ConfigBounds) -> tuple[str, ...]:
    """Every config bound `values` breaks, in the specification's declared order.

    A value that is not a whole number breaks its field's bound.
    """
    return tuple(
        name
        for name, field, least in _BOUNDS
        if not (is_whole_int(value := getattr(values, field)) and value >= least)
    )


def config_refusal(values: _ConfigBounds) -> ConfigRefused | None:
    """The refusal of `values`, or `None` when they break no bound."""
    broken = broken_bounds(values)
    if not broken:
        return None
    held = ((field, getattr(values, field)) for _, field, _ in _BOUNDS)
    return ConfigRefused(broken, tuple((field, value) for field, value in held if not is_whole_int(value)))


@dataclass(frozen=True)
class Config:
    lease_ttl: Duration = 5 * MINUTE
    max_consecutive_expiries: int = 3
    max_pull_batch: int = 100
    superseded_ttl: Duration = 12 * HOUR
    dead_letter_ttl: Duration = 12 * HOUR

    def __post_init__(self) -> None:
        refusal = config_refusal(self)
        if refusal is not None:
            raise refusal
