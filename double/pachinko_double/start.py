"""The specification's Deployment start section: `StartDeployment` on `Start()`.

`StartDeployment` checks `Queues.count = 0` first and then the five config
bounds in the specification's declared order:

- `config.max_consecutive_expiries >= 1` (`ExpiryLimitPositive`)
- `config.max_pull_batch >= 1` (`PullBatchPositive`)
- `config.lease_ttl >= 0.seconds` (`LeaseTtlNonNegative`)
- `config.superseded_ttl >= 0.seconds` (`SupersededTtlNonNegative`)
- `config.dead_letter_ttl >= 0.seconds` (`DeadLetterTtlNonNegative`)

When every guard holds, it creates the deployment's `Queue` with
`next_position = 0`, `latest = None` (the floor `earliest_timestamp()`, with no
clock read) and `last_lease_id = 0`, and answers nothing. When any config bound
fails on an unstarted deployment, `START` refuses with `ConfigRefused` naming
every broken bound in declared order (`StartRefusals`) and creates no queue. A
value that is not a whole number breaks its field's bound, and the message names
the field and the value too (spec note N09).
`Queues.count = 0` is structural with no named refusal (`Start` is a one-time
boundary event), so dispatching `Start()` against an already-started deployment
raises `Defect`.
"""

from dataclasses import dataclass

from .config import broken_bounds, config_refusal
from .inspection import ConfigValues
from .model import Timestamp
from .refusals import Refusal
from .rules import SPECIFICATION, Defect, NoGuardHolds, Rule, Table


@dataclass(frozen=True)
class Start:
    """The `Start()` trigger provided by `surface Deployment`."""


@dataclass(frozen=True)
class DeploymentView:
    """What `StartDeployment`'s guard reads: the deployment's config and queue count."""

    config: ConfigValues
    queues_count: int = 0


@dataclass(frozen=True)
class CreatedQueue:
    """The initial `Queue` fields written by `StartDeployment`."""

    next_position: int
    latest: Timestamp | None
    last_lease_id: int


class StartOutcome:
    """What `StartDeployment`'s effect writes through: the created `Queue` fields."""

    def __init__(self) -> None:
        self.created: CreatedQueue | None = None

    def create_queue(self, *, next_position: int, latest: Timestamp | None, last_lease_id: int) -> None:
        if self.created is not None:
            raise Defect("StartDeployment already created a Queue")
        self.created = CreatedQueue(
            next_position=next_position,
            latest=latest,
            last_lease_id=last_lease_id,
        )


# rule StartDeployment ----------------------------------------------------


def _start_deployment_guard(view: DeploymentView, trigger: Start) -> bool:
    # requires: Queues.count = 0
    # requires: config.max_consecutive_expiries >= 1
    # requires: config.max_pull_batch >= 1
    # requires: config.lease_ttl >= 0.seconds
    # requires: config.superseded_ttl >= 0.seconds
    # requires: config.dead_letter_ttl >= 0.seconds
    return view.queues_count == 0 and not broken_bounds(view.config)


def _start_deployment(view: DeploymentView, outcome: StartOutcome, trigger: Start) -> None:
    # ensures: Queue.created(next_position: 0, latest: earliest_timestamp(), last_lease_id: 0)
    outcome.create_queue(next_position=0, latest=None, last_lease_id=0)


def _start_refusal(view: DeploymentView, trigger: Start) -> Refusal:
    if view.queues_count != 0:
        raise Defect("StartDeployment requires Queues.count = 0; Start is a one-time boundary event")
    refusal = config_refusal(view.config)
    if refusal is None:
        raise Defect("no Start rule answered a valid unstarted deployment")
    return refusal


START = SPECIFICATION.register(
    Table(
        "Start",
        (Rule("StartDeployment", _start_deployment_guard, _start_deployment),),
        NoGuardHolds.REFUSAL,
        _start_refusal,
    )
)
