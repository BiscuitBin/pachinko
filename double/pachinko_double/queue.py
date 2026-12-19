"""`Queue`, the facade: one method per trigger a surface provides.

Every method hands its trigger to the one apply step, `Queue._apply`, which
makes the whole outcome of that trigger, in this order:

- It reads the clock at most once, the first time a guard, a refusal or an
  effect reads `now` from its view; that one value is held at `queue.latest`
  (`max(reading, latest)`) for the whole outcome, since every view of the
  outcome shares one reader, and writes `queue.latest` back when committed. An
  outcome whose rules never read `now`, such as a refused mark or a publish
  into a new pocket, neither reads a clock nor advances `latest`.
- It dispatches the trigger through its table (rules.py), on a working copy
  of the state.
- It dispatches each event an effect emitted, first in first out, through
  that event's table, each guard reading the state the rules before it left.
- It runs the invariant checker once, on the state after the whole chain,
  and raises `InvariantsBroken` naming each invariant that fails.
- Only then does it commit the working copy. A refusal, a defect or a broken
  invariant anywhere in the chain leaves the queue as it was.
- It returns what an effect handed back through `Outcome.answer`, the
  trigger's answer to its caller; a trigger that answers nothing (such as
  clock ticks) returns None. An answer never leaves an outcome that is
  refused, defective or breaks an invariant.

The apply step is the only place that allots positions: an effect asks its
`Outcome` for one, and the outcome takes `next_position` and advances it.
"""

from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from . import consuming, decay, expiry, lease_end, publish, pull, settle, start
from .config import Config
from .consuming import LeaseView
from .effects import Clock, LeaseIds, is_uuid_v7
from .inspection import ConfigValues, Snapshot, View
from .invariants import InvariantsBroken, check
from .model import (
    DeadLetter,
    Lease,
    LeaseStatus,
    Pocket,
    PocketFate,
    PublishOutcome,
    Record,
    SupersededRecord,
    Timestamp,
    TraceContext,
)
from .pull import Batch, NoPocketAvailable, NothingClaimed
from .rules import Defect, Table, dispatch

# The tables of the events a rule emits, by event type.
EVENT_TABLES: Mapping[type, Table] = {
    publish.PocketTouched: publish.POCKET_TOUCHED,
    pull.Handed: pull.HANDED,
    lease_end.Freed: lease_end.FREED,
    expiry.LeaseLapsed: expiry.LEASE_LAPSED,
}

type Entity = Pocket | Record | Lease | SupersededRecord | DeadLetter

# Each keyed entity's collection in the state, and its key there.
_KEYED: dict[type, tuple[str, Callable[[Any], Any]]] = {
    Pocket: ("pockets", lambda e: e.key),
    Record: ("records", lambda e: (e.pocket, e.key)),
    Lease: ("leases", lambda e: e.id),
}
# The shed queues are lists: their entries have no key of their own.
_LISTED: dict[type, str] = {SupersededRecord: "superseded", DeadLetter: "dead_letters"}


@dataclass
class _State:
    """The queue's mutable state, which only the apply step changes.

    It holds nothing for a consumer id: an id is found only in the leases
    and the dead letters that carry it. `StartDeployment` initializes
    `next_position` to 0, `last_lease_id` to 0 and `latest` to None
    (`earliest_timestamp()`, strictly before any integer clock reading,
    with no clock read at start), so the first timestamped step stamps
    its reading without holding it back.
    """

    next_position: int = 0
    last_lease_id: int = 0
    latest: Timestamp | None = None
    pockets: dict[str, Pocket] = field(default_factory=dict)
    records: dict[tuple[str, str], Record] = field(default_factory=dict)
    leases: dict[int, Lease] = field(default_factory=dict)
    superseded: list[SupersededRecord] = field(default_factory=list)
    dead_letters: list[DeadLetter] = field(default_factory=list)

    def copy(self) -> "_State":
        return _State(
            next_position=self.next_position,
            last_lease_id=self.last_lease_id,
            latest=self.latest,
            pockets=dict(self.pockets),
            records=dict(self.records),
            leases=dict(self.leases),
            superseded=list(self.superseded),
            dead_letters=list(self.dead_letters),
        )

    def snapshot(self, config: ConfigValues) -> Snapshot:
        return Snapshot(
            config=config,
            next_position=self.next_position,
            last_lease_id=self.last_lease_id,
            latest=self.latest,
            pockets=tuple(self.pockets.values()),
            records=tuple(self.records.values()),
            leases=tuple(self.leases.values()),
            superseded=tuple(self.superseded),
            dead_letters=tuple(self.dead_letters),
        )


@dataclass(frozen=True)
class TickReport:
    """What one `Queue.tick()` did, in the order it did it (`TickReportsLeasesAndCounts`).

    `lapsed` holds each lease the tick lapsed, in lapse order, as the state
    keeps it once ended: status expired, `ended_at` the tick's `at`.
    `decayed_superseded` and `decayed_dead_letters` are the counts of entries
    that decayed.
    """

    lapsed: tuple[Lease, ...] = ()
    decayed_superseded: int = 0
    decayed_dead_letters: int = 0


class _Instant:
    """A clock that answers one timestamp: the held `at` one tick uses."""

    def __init__(self, now: Timestamp) -> None:
        self._now = now

    def now(self) -> Timestamp:
        return self._now


class _Now:
    """`at` for one outcome: `max(clock.now(), latest)` evaluated once, when first asked."""

    def __init__(self, clock: Clock, latest: Timestamp | None) -> None:
        self._clock = clock
        self._latest = latest
        self._value: Timestamp | None = None

    @property
    def held(self) -> Timestamp | None:
        return self._value

    def __call__(self) -> Timestamp:
        if self._value is None:
            reading = self._clock.now()
            self._value = reading if self._latest is None else max(reading, self._latest)
        return self._value


class Outcome:
    """What an effect writes through: the working state of one outcome.

    It only writes. An effect creates, replaces and removes entities, emits
    events, allots a position, draws a lease id and gives the trigger's
    answer through it, and reads the state, the config and `now` from its
    `View`. Entities are frozen, so an effect changes one by `replace`-ing it
    with a new value under the same key.
    """

    def __init__(self, state: _State, lease_ids: LeaseIds) -> None:
        self._state = state
        self._lease_ids = lease_ids
        self.events: deque[Any] = deque()
        self._answer: Any = None
        self._answered = False

    def answer(self, value: Any) -> None:
        """What the trigger hands back to its caller, such as Pull's `Batch`.

        One outcome hands back at most one answer, and the apply step returns
        it only once the outcome is checked and committed. The value goes back
        exactly as given: an effect that answers with entities it read from
        the view hands back those entities as they were before the chain ran.
        """
        if self._answered:
            raise Defect(f"the outcome already answers {self._answer!r}")
        self._answer = value
        self._answered = True

    def allot_position(self) -> int:
        """`let position = queue.next_position` with `queue.next_position = position + 1`."""
        position = self._state.next_position
        self._state.next_position = position + 1
        return position

    def draw_lease_id(self, at: Timestamp) -> int:
        """`let lease_id = new_lease_id(at, queue.last_lease_id)` with
        `requires: lease_id > queue.last_lease_id` and
        `ensures: queue.last_lease_id = lease_id`, where `at` is the claim's
        held time `max(now, queue.latest)` (its `granted_at`).

        Only `PullClaimsFrontPocket` calls this (spec note N15). The new id
        must be strictly above `last_lease_id` and a 128-bit version 7 UUID
        (`ver = 0b0111`, `var = 0b10`); otherwise `Defect` is raised before the
        working copy commits, leaving `last_lease_id`, `latest`, and the rest
        of the queue unchanged.
        """
        last = self._state.last_lease_id
        lease_id = self._lease_ids.next_id(at, last)
        if lease_id <= last:
            raise Defect(f"lease id {lease_id!r} is not above last_lease_id {last!r}")
        if not is_uuid_v7(lease_id):
            raise Defect(f"lease id {lease_id!r} is not an RFC 9562 version 7 UUID")
        self._state.last_lease_id = lease_id
        return lease_id

    def emit(self, event: Any) -> None:
        self.events.append(event)

    def create(self, entity: Entity) -> None:
        if type(entity) in _LISTED:
            getattr(self._state, _LISTED[type(entity)]).append(entity)
            return
        collection, key = self._keyed(entity)
        if key in collection:
            raise Defect(f"{type(entity).__name__} {key!r} already exists")
        collection[key] = entity

    def replace(self, entity: Entity) -> None:
        collection, key = self._keyed(entity)
        if key not in collection:
            raise Defect(f"{type(entity).__name__} {key!r} does not exist")
        collection[key] = entity

    def remove(self, entity: Entity) -> None:
        if type(entity) in _LISTED:
            entries = getattr(self._state, _LISTED[type(entity)])
            if entity not in entries:
                raise Defect(f"{type(entity).__name__} {entity!r} is not in the state")
            entries.remove(entity)
            return
        collection, key = self._keyed(entity)
        if collection.get(key) != entity:
            raise Defect(f"{type(entity).__name__} {key!r} is not as the rule read it")
        del collection[key]

    def _keyed(self, entity: Entity) -> tuple[dict[Any, Any], Any]:
        name, key_of = _KEYED[type(entity)]
        return getattr(self._state, name), key_of(entity)


class Queue:
    """The deployment's one queue, driven one trigger at a time."""

    def __init__(self, config: Config = Config(), *, clock: Clock, lease_ids: LeaseIds) -> None:
        config_values = ConfigValues.of(config)
        outcome = start.StartOutcome()
        dispatch(start.START, start.DeploymentView(config_values, queues_count=0), outcome, start.Start())
        if outcome.created is None:
            raise Defect("StartDeployment created no Queue")
        state = _State(
            next_position=outcome.created.next_position,
            last_lease_id=outcome.created.last_lease_id,
            latest=outcome.created.latest,
        )
        violations = check(state.snapshot(config_values))
        if violations:
            raise InvariantsBroken(violations)
        self._config_values = config_values
        self._clock = clock
        self._lease_ids = lease_ids
        self._state = state

    def snapshot(self) -> Snapshot:
        """The inspection seam: the whole committed state, immutable."""
        return self._state.snapshot(self._config_values)

    # Publish -------------------------------------------------------------

    def publish(
        self,
        pocket_key: str,
        record_key: str,
        rank: int,
        payload: bytes,
        *,
        trace_context: TraceContext | None = None,
    ) -> PublishOutcome:
        """`Publish(pocket_key, record_key, rank, payload)`: its `PublishOutcome` answer."""
        return self._apply(publish.PUBLISH, publish.Publish(pocket_key, record_key, rank, payload, trace_context))

    # Pull ----------------------------------------------------------------
    #
    # A pull, an ack, a nack, a renew and a release each take the consumer id
    # their caller sends. Nothing registers an id, and no method asks whether
    # one was sent before (`ConsumerIdAcceptedOnFirstUse`): a pull is judged
    # by the Pull rules, and each lease action by the lease it names.

    def pull(self, consumer_id: str, limit: int) -> Batch | NoPocketAvailable | NothingClaimed:
        """`Pull(consumer, limit)`: the pull's answer, a `Batch`, `NoPocketAvailable` or `NothingClaimed`."""
        return self._apply(pull.PULL, pull.Pull(consumer_id, limit))

    # Ack and nack --------------------------------------------------------

    def ack(self, consumer_id: str, lease_id: int, pocket_key: str, record_key: str) -> Timestamp:
        """`Ack(consumer, lease, pocket_key, record_key)`, naming the lease by its id; answers the new `expires_at`."""
        return self._apply(settle.ACK, settle.Ack(consumer_id, lease_id, pocket_key, record_key))

    def nack(self, consumer_id: str, lease_id: int, pocket_key: str, record_key: str) -> Timestamp:
        """`Nack(consumer, lease, pocket_key, record_key)`, naming the lease by its id; answers the new `expires_at`."""
        return self._apply(settle.NACK, settle.Nack(consumer_id, lease_id, pocket_key, record_key))

    # Renew and release ---------------------------------------------------

    def renew(self, consumer_id: str, lease_id: int) -> Timestamp:
        """`Renew(consumer, lease)`, naming the lease by its id (N05); answers the new `expires_at`."""
        return self._apply(settle.RENEW, settle.Renew(consumer_id, lease_id))

    def release(self, consumer_id: str, lease_id: int) -> tuple[PocketFate, int]:
        """`Release(consumer, lease)`, naming the lease by its id; answers `(pocket, lease_id)`.

        The release and every `Freed` it sends are one outcome, checked once.
        """
        return self._apply(settle.RELEASE, settle.Release(consumer_id, lease_id))

    # The clock -----------------------------------------------------------

    def tick(self) -> TickReport:
        """Apply `TickMovesTimeOn` and every temporal trigger due at `at = max(now, latest)`.

        The double has no background time: a lease lapses and an entry decays
        only here. The clock is read once, held at `queue.latest`, and that
        one `at` goes to `due_lapses`, `due_superseded`, `due_dead_letters` and
        every outcome of the tick. `Tick()` runs first, so even a tick with
        nothing due commits `TickMovesTimeOn` (`TickMovesTimeOn`); then each
        due lapse is its own outcome, `LeaseLapses` and its expiry rule and
        every `Freed`, checked once; then each due decay is its own outcome,
        checked once (spec notes N33 to N35).

        The lapses come first, in `expiry.due_lapses` order. The decays due
        are read from the state the lapses left, so an entry a lapse creates
        with a zero TTL decays in the same tick: once a tick returns, nothing
        is due at `at`.
        """
        reading = self._clock.now()
        latest = self._state.latest
        at = reading if latest is None else max(reading, latest)
        instant = _Instant(at)
        self._apply(expiry.TICK, expiry.Tick(), clock=instant)
        lapsed: list[Lease] = []
        for lease in expiry.due_lapses(self.snapshot(), at):
            self._apply(expiry.LEASE_EXPIRES_AT, expiry.LeaseExpiresAt(lease.id), clock=instant)
            ended = self._state.leases[lease.id]
            if lease.status is LeaseStatus.ACTIVE and ended.status is LeaseStatus.EXPIRED:
                lapsed.append(ended)
        state = self.snapshot()
        decayed_superseded = sum(
            1
            for shed in decay.due_superseded(state, at)
            if self._apply(decay.SUPERSEDED_RECORD_EXPIRES_AT, decay.SupersededRecordExpiresAt(shed), clock=instant)
            is not None
        )
        decayed_dead_letters = sum(
            1
            for letter in decay.due_dead_letters(state, at)
            if self._apply(decay.DEAD_LETTER_EXPIRES_AT, decay.DeadLetterExpiresAt(letter), clock=instant)
            is not None
        )
        return TickReport(
            lapsed=tuple(lapsed),
            decayed_superseded=decayed_superseded,
            decayed_dead_letters=decayed_dead_letters,
        )

    # The Consuming surface's exposure ------------------------------------

    def lease_view(self, consumer_id: str) -> LeaseView | None:
        """The consumer's active lease and its held records, or None (consuming.py).

        A read, not a trigger: it reads the committed snapshot, no clock and
        no rule. An id that holds no active lease is answered None, whether
        or not it was ever sent before (N22).
        """
        return consuming.lease_view(self.snapshot(), consumer_id)

    # The apply step ------------------------------------------------------

    def _apply(
        self,
        table: Table,
        trigger: Any,
        *,
        event_tables: Mapping[type, Table] | None = None,
        clock: Clock | None = None,
    ) -> Any:
        """Make the whole outcome of one trigger, check it, then commit it.

        It returns the outcome's answer, what an effect gave `Outcome.answer`,
        or None when no effect answered.

        `event_tables` replaces `EVENT_TABLES` for a test that drives the apply
        step with scratch tables. `clock` replaces the queue's clock for this
        outcome: `tick()` passes the one held instant it read.
        """
        routes = EVENT_TABLES if event_tables is None else event_tables
        now = _Now(self._clock if clock is None else clock, self._state.latest)
        outcome = Outcome(self._state.copy(), self._lease_ids)
        self._dispatch(table, trigger, outcome, now)
        while outcome.events:
            event = outcome.events.popleft()
            if type(event) not in routes:
                raise Defect(f"no table answers the event {event!r}")
            self._dispatch(routes[type(event)], event, outcome, now)
        if now.held is not None:
            outcome._state.latest = now.held
        after = outcome._state.snapshot(self._config_values)
        violations = check(after)
        if violations:
            raise InvariantsBroken(violations)
        self._state = outcome._state
        return outcome._answer

    def _dispatch(self, table: Table, trigger: Any, outcome: Outcome, now: _Now) -> None:
        view = View(outcome._state.snapshot(self._config_values), now)
        dispatch(table, view, outcome, trigger)
