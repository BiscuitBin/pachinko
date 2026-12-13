"""`Config`: the specification's five settings, with its defaults.

Durations are whole milliseconds (spec note N01). `StartDeployment` requires the
five configuration bounds before creating a `Queue`, and `StartRefusals` refuses
a config that breaks any of them with `ConfigRefused` naming every broken bound
in the module's declared order. `Config` enforces the same five bounds when it
is made so no invalid `Config` can be built, and `start.START` checks them again
when starting a deployment; the invariant checker reads the same five bounds
from every snapshot.
"""

from dataclasses import dataclass
from typing import Protocol

from .model import HOUR, MINUTE, Duration
from .refusals import ConfigRefused


class _ConfigBounds(Protocol):
    lease_ttl: Duration
    max_consecutive_expiries: int
    max_pull_batch: int
    superseded_ttl: Duration
    dead_letter_ttl: Duration


def broken_bounds(values: _ConfigBounds) -> tuple[str, ...]:
    """Every config bound `values` breaks, in the specification's declared order."""
    holds = (
        ("ExpiryLimitPositive", values.max_consecutive_expiries >= 1),
        ("PullBatchPositive", values.max_pull_batch >= 1),
        ("LeaseTtlNonNegative", values.lease_ttl >= 0),
        ("SupersededTtlNonNegative", values.superseded_ttl >= 0),
        ("DeadLetterTtlNonNegative", values.dead_letter_ttl >= 0),
    )
    return tuple(name for name, held in holds if not held)


@dataclass(frozen=True)
class Config:
    lease_ttl: Duration = 5 * MINUTE
    max_consecutive_expiries: int = 3
    max_pull_batch: int = 100
    superseded_ttl: Duration = 12 * HOUR
    dead_letter_ttl: Duration = 12 * HOUR

    def __post_init__(self) -> None:
        broken = broken_bounds(self)
        if broken:
            raise ConfigRefused(broken)
