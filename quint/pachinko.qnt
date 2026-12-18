// -*- mode: Bluespec; -*-
//
// A Quint model of the Pachinko queue.
//
// docs/specs/pachinko.allium decides what the queue does. This model is derived
// from it and from nothing else, and never leads it: decision 0022,
// docs/decisions/0022-quint-model-of-the-queue.md. Sections follow the Allium's
// order. A rule of the Allium is an action branch, a `guard_`, an `effect_` and
// a `witness_`; a rule that answers a trigger another rule sends is a link of
// that rule's chain in place of a branch, and `chained` says when it fired. An
// invariant of the Allium is a property under its Allium name.
// A property is a `val` whose name starts with an upper-case letter, or
// `effect_<Rule>`; no definition uses the `invariant` qualifier, so a `verify`
// checks only the properties named on its command line.
//
// The start (`init`) is a successful `StartDeployment` (the zero-queue pre-state
// is implicit, so every reachable state is a started deployment): `init` requires
// the modelled config bound (`max_pull_batch >= 1`) and creates an empty queue
// with `next_position` 0 and `last_lease_id` 0 — no pocket, no record, no lease
// and no superseded record. The publish rules build every later state.
//
// The four publish rules read no size: no guard below counts the pockets, the
// records or the superseded queue, so none refuses a publish for capacity. That
// is shown by reading the four guards, not by a property.
//
// The record-name grammar (`valid_record_name` and `valid_pocket_key` in
// docs/specs/pachinko.allium, decision 0030) is abstracted: Quint has no UTF-8
// byte-length or string-splitting operators, so `init` picks any validity
// relation `validNames` over `tuples(pocketKeys, recordKeys)` that keeps the
// one assumption `PocketKeyValid` needs — `(p, k)` valid implies `(p, "x")`
// valid — and every step keeps it unchanged. The model checks the queue against
// every such validity rule; the concrete grammar (UTF-8 encodability,
// `/`-segment splitting, the 1,024-byte combined UTF-8 cap, NUL/CR/LF, `.` and
// `..` segments, and no normalisation) and that assumption itself are checked
// by `crates/libpachinko` and `double/`, and wire percent-encoding is checked
// by `crates/pachinko`.
//
// Not yet modelled
//
// One line for each behaviour the Allium allows and the model lacks, with the
// ticket that adds it. That ticket deletes the line.
//
// - Ack and nack (including their `pocket_key` argument, `pocket.key = pocket_key` and `RecordNotHeld` for a wrong pocket), renew, their answers `Marked` and `Renewed` (see QM09 for `expires_at`), the marks acked and nacked (a held record's mark is only ever unsettled), the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
// - `DeadLetterRecordNameValid` (DeadLetter: `valid_record_name(pocket.key, key)`) and `DeadLetterRankInRange` (DeadLetter: `valid_rank(rank)`): the model has no dead-letter queue, so no property checks a dead letter's record name or rank (QM06)
// - ReleaseIdlesEmptyPocket and ReviveIdlePocket: no release idles a pocket, no step answers `Released` with `FateIdle`, and no pocket is idle (QM06)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveIdlePocket: no pocket is idle, so no publish revives one (QM06)
// - What `ending_records` holds: it is empty, so every release that a rule answers requeues its pocket (QM06 and QM07)
// - DeferBehindHeldVersion: a publish in range with a valid record name above the stored rank onto a held key with nothing deferred is a step no rule answers, so it changes nothing and answers `NoAnswer` where the Allium defers it and answers `Published` with `PublishOutcome.superseded` (QM07)
// - The held case of Supersede, a held record with a version already deferred: nothing is deferred, so Supersede has its queued case only (QM07)
// - Deferral behind a held version, with SupersedeUnsettledHeldVersion, ConsumeAckedVersionQueueDeferred and DeadLetterNackedVersionQueueDeferred, which answer `Freed` where a newer version is deferred (QM07)
// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveParkedPocket: no pocket is parked, so no publish revives one (QM08)
// - The order of a lease's held records, smallest position first: `held_records` is a set, so nothing lists them in order and a lease end's `Freed` is sent in no stated order; no rule that answers `Freed` creates an entry yet, so the order shows nowhere (QM06)
// - The clock, `Queue.latest`, every timestamp, the TTLs and decay (`SupersededRecordDecays` and `DeadLetterDecays`); `Batch` carries no `expires_at` (`Marked` and `Renewed` wait for ack, nack and renew under QM06 as well), and beside its batch and the batch's `Handed`, PullWithinLease writes only `lease.expires_at` and `queue.latest`, which the model does not write, so a pull within a lease extends nothing and moves no clock yet and no mutant can catch a broken extension (QM09)
// - `TickMovesTimeOn`, `ensures: queue.latest = at` on the modelled rules that read the clock (`Supersede`, `DropStalePublish`, `PullWithinLease`, `PullClaimsFrontPocket` and `ReleaseRequeuesPocket`), the time `at` carried by `LeaseLapsed`, the five latest-time invariants (`GrantedNotAfterLatest`, `EndedNotAfterLatest`, `ShedNotAfterLatest`, `HeldNackNotAfterLatest`, `DeadLetterNackNotAfterLatest`), the four `Timekeeping` guarantees (`TimeNeverDecreases`, `TickDrains`, `TickAppliesInOrder`, `TickReportsLeasesAndCounts`), and `ExpiryRecoversWithinTtl` (QM09; untimed `LeaseLapses` and parking wait for QM08)
// - The lease id's UUIDv7 timestamp, its relation to `at` (`max(now, queue.latest)`), and its stepping where no id stamped `at` would be above `last_lease_id`: without a clock the model takes the next integer above `last_lease_id` and checks uniqueness and monotonicity only (QM09)
module pachinko {
  // ---------------------------------------------------------------------------
  // Domains
  // ---------------------------------------------------------------------------

  // An instance at the foot of this file sets these. Each constant enters with
  // the ticket that first reads it.
  const payloadTags: Set[str]
  const consumerIds: Set[str]
  const pocketKeys: Set[str]
  const recordKeys: Set[str]
  const ranks: Set[int]
  const pullLimits: Set[int]

  // config.max_pull_batch. StartDeployment (`init`) requires `max_pull_batch >= 1`,
  // and PullBatchPositive restates it for every started state (decision 0022).
  const max_pull_batch: int

  // ---------------------------------------------------------------------------
  // Entities
  // ---------------------------------------------------------------------------

  // Pocket. Its key is its key in `pockets`. Its position is the Allium's
  // "when status = queued | leased": an idle or a parked pocket has
  // `NoPosition`. No pocket is idle or parked yet, so nothing writes it.
  type PocketStatus = PocketQueued | PocketLeased | PocketIdle | PocketParked
  type PocketPosition = NoPosition | PositionAt(int)
  type Pocket = { status: PocketStatus, position: PocketPosition }

  // Payload. The Allium's is opaque, and it is its own argument of `Publish`,
  // beside the pocket key, the record key and the rank. The model's is a tag,
  // the payload's own input and one of `payloadTags`, with the publish's three
  // other arguments, so two publishes carry the same payload only if they have
  // the same tag, pocket key, record key and rank.
  type Payload = { tag: str, pocket: str, key: str, rank: int }

  // Record. Its pocket and its key are its key in `records`. A held record
  // carries what the Allium gives a record "when status = held": `held_rank`,
  // `held_payload`, `mark` and `deferred_position`; a queued one has none of
  // them. `nacked_at` is a timestamp and is not modelled yet. Only
  // `MarkUnsettled` and `NothingDeferred` are written so far.
  type Mark = MarkUnsettled | MarkAcked | MarkNacked
  type DeferredPosition = NothingDeferred | DeferredAt(int)
  type Held = { held_rank: int, held_payload: Payload, mark: Mark, deferred_position: DeferredPosition }
  type RecordStatus = RecordQueued | RecordHeld(Held)
  type Record = { rank: int, payload: Payload, position: int, status: RecordStatus }

  // SupersededRecord. Its pocket is named by its key.
  type ShedReason = ReasonSuperseded | ReasonStale
  type SupersededRecord = { pocket: str, key: str, rank: int, payload: Payload, reason: ShedReason }

  // Lease. `id` is the Allium's `Lease.id`, an integer above `last_lease_id`
  // when granted; without a clock the model does not form a UUIDv7 timestamp
  // (see "Not yet modelled"). `Batch`, `Released`, `StepRelease`,
  // `LeaseNotActive` and `LeaseNotYours` name a lease by its `id`, and
  // `release` looks it up in `leases` by `id`. An ended lease stays in the
  // list, so an action can name one and properties over every granted lease
  // can read it. Its consumer is the consumer id the pull sent: the Allium's
  // `Lease.consumer` is a String, and nothing registers an id, so the state
  // holds no consumer.
  type LeaseStatus = LeaseActive | LeaseReleased | LeaseExpired
  type Lease = { id: int, pocket: str, consumer: str, status: LeaseStatus }

  // The queue's state. `next_position` and `last_lease_id` are the Queue's;
  // `superseded` holds the superseded records in the order they were shed.
  type State = {
    next_position: int,
    last_lease_id: int,
    pockets: str -> Pocket,
    records: (str, str) -> Record,
    superseded: List[SupersededRecord],
    leases: List[Lease],
  }

  // One variant for each Allium rule the model has so far, spelt as the Allium
  // spells it.
  type Rule =
    | PublishIntoNewPocket
    | PublishNewKey
    | Supersede
    | DropStalePublish
    | PullWithinLease
    | PullClaimsFrontPocket
    | HoldRecord
    | PullFindsNoPocket
    | PullClaimsNothing
    | ReleaseRequeuesPocket
    | RequeueUnsettledRecord

  // The step taken, with the arguments `step` chose (`StepRelease.lease` is a
  // `Lease.id`, the Allium's `lease_id`).
  type Step =
    | StepInit
    | StepPublish({ tag: str, pocket: str, key: str, rank: int })
    | StepPull({ consumer: str, limit: int })
    | StepRelease({ consumer: str, lease: int })

  // A record of a batch: its key, with the rank and payload it was handed out
  // with: what the Consuming surface exposes of a held record, less its mark.
  type HandedRecord = { key: str, held_rank: int, held_payload: Payload }

  // What a publish answers (`PublishOutcome` in the Allium) and what becomes of
  // a released lease's pocket (`PocketFate` in the Allium; `FateIdle` waits
  // for `ReleaseIdlesEmptyPocket`, QM06).
  type PublishOutcome = OutcomeCreated | OutcomeNewKey | OutcomeSuperseded | OutcomeStale
  type PocketFate = FateQueued | FateIdle

  // What a step handed back. `Published` carries the outcome of a publish rule;
  // `Batch` names its lease by id and its pocket, with its records in the order
  // they were handed out (`expires_at` waits for the clock, QM09);
  // `NoPocketAvailable` and `NothingClaimed` name the consumer; `Released`
  // carries the consumer, the lease's id and the pocket's fate; the five
  // refusal variants (`RankOutOfRange`, `InvalidRecordName`, `EqualRank`,
  // `LeaseNotActive`, `LeaseNotYours`) carry the arguments that identify what
  // was refused (decisions 0025 and 0030; `RecordNotHeld` and `MarkConflict`
  // wait for ack and nack, QM06; `ConfigRefused` has no variant, since `init`
  // is a successful start); `NoAnswer` answers a step no rule accepts that is
  // not a refusal of this contract (`awaitsDeferBehindHeldVersion` before QM07
  // and unreachable restatement fallbacks).
  type Answer =
    | NoAnswer
    | Published({ pocket_key: str, record_key: str, outcome: PublishOutcome })
    | Batch({ consumer: str, lease: int, pocket: str, records: List[HandedRecord] })
    | NoPocketAvailable({ consumer: str })
    | NothingClaimed({ consumer: str })
    | Released({ consumer: str, lease: int, pocket: PocketFate })
    | RankOutOfRange({ pocket_key: str, record_key: str, rank: int })
    | InvalidRecordName({ pocket_key: str, record_key: str })
    | EqualRank({ pocket_key: str, record_key: str, rank: int })
    | LeaseNotActive({ consumer: str, lease: int })
    | LeaseNotYours({ consumer: str, lease: int })

  var state: State

  // The validity relation: a rigid state variable (not a ghost — the publish
  // guards and `publishRefusal` read it). `init` draws any relation over
  // `tuples(pocketKeys, recordKeys)` that keeps the one assumption
  // `PocketKeyValid` needs — `(p, k)` valid implies `(p, "x")` valid — and
  // every step keeps `validNames' = validNames`.
  var validNames: Set[(str, str)]

  // The ghosts. No guard and no effect on the state reads one.
  // `fired`: the rules the last step fired. `last`: the step taken. `answer`:
  // what it handed back. `prev`: the state before it.
  var fired: Set[Rule]
  var last: Step
  var answer: Answer
  var prev: State

  // Lease{consumer: consumer, status: active}: the active leases that carry
  // the consumer id, by index.
  pure def consumer_active_leases(s: State, consumer: str): Set[int] =
    s.leases.indices().filter(i => s.leases[i].consumer == consumer and s.leases[i].status == LeaseActive)

  // Pocket.active_leases: leases where status = active, by index.
  pure def pocket_active_leases(s: State, pocket: str): Set[int] =
    s.leases.indices().filter(i => s.leases[i].pocket == pocket and s.leases[i].status == LeaseActive)

  // Pocket.records: Record with pocket = this.
  pure def pocket_records(s: State, pocket: str): Set[(str, str)] =
    s.records.keys().filter(r => r._1 == pocket)

  // Pocket.queued_records: records where status = queued.
  pure def queued_records(s: State, pocket: str): Set[(str, str)] =
    pocket_records(s, pocket).filter(r => s.records.get(r).status == RecordQueued)

  // Whether a record is held.
  pure def isHeld(record: Record): bool =
    match record.status {
      | RecordHeld(held) => true
      | RecordQueued => false
    }

  // Pocket.held_records: records where status = held.
  pure def held_records(s: State, pocket: str): Set[(str, str)] =
    pocket_records(s, pocket).filter(r => isHeld(s.records.get(r)))

  // Pocket.ending_records: the records a lease's end removes. Empty until a
  // record can be held and marked.
  pure def ending_records(s: State, pocket: str): Set[(str, str)] =
    Set()

  // Pockets where status = queued.
  pure def queued_pockets(s: State): Set[str] =
    s.pockets.keys().filter(p => s.pockets.get(p).status == PocketQueued)

  // ---------------------------------------------------------------------------
  // Pocket order
  // ---------------------------------------------------------------------------

  // The three definitions through which a guard or an action reads or writes
  // the pocket order. No action names a pocket's `position` outside this
  // section. The two position invariants and the effects of the first publish
  // into a pocket, the claim and the release name it themselves, from the
  // Allium.

  // min_by(free, p => p.position): the queued pocket with the smallest
  // position. It yields "" where no pocket is queued, and is read only behind
  // `queued_pockets(s).size() > 0`. A fold, not `chooseSome`: the pinned Rust
  // evaluator, which names a violated property, does not support `chooseSome`.
  // Every queued pocket has a position (PocketPositionsBelowNext), so neither
  // `NoPosition` arm is taken.
  pure def frontPocket(s: State): str = {
    val free = queued_pockets(s)
    free.fold("", (front, p) =>
      match s.pockets.get(p).position {
        | PositionAt(at) =>
            if (free.forall(q =>
              match s.pockets.get(q).position {
                | PositionAt(other) => at <= other
                | NoPosition => false
              })) p else front
        | NoPosition => front
      })
  }

  // The state with `pocket` at the back: at `next_position`, and the counter
  // advanced. For a pocket the state holds.
  pure def atBack(s: State, pocket: str): State = {
    ...s,
    pockets: s.pockets.setBy(pocket, p => { ...p, position: PositionAt(s.next_position) }),
    next_position: s.next_position + 1,
  }

  // The state with a new pocket, queued, at the back: at `next_position`, and
  // the counter advanced. For a pocket key the state has no pocket of.
  pure def newAtBack(s: State, pocket: str): State = {
    ...s,
    pockets: s.pockets.put(pocket, { status: PocketQueued, position: PositionAt(s.next_position) }),
    next_position: s.next_position + 1,
  }

  // ---------------------------------------------------------------------------
  // Start
  // ---------------------------------------------------------------------------

  // An empty deployment created by StartDeployment: `next_position` is 0,
  // `last_lease_id` is 0 (decision 0025 consequence 3), nothing has been
  // published, and no lease was granted.
  pure val emptyDeployment: State = {
    next_position: 0,
    last_lease_id: 0,
    pockets: Map(),
    records: Map(),
    superseded: List(),
    leases: List(),
  }

  // A successful StartDeployment: requires the modelled config bound before
  // creating the Queue; the zero-queue pre-state is implicit (decision 0022).
  // `qm05-zero-pull-batch.patch` sets `max_pull_batch = 0` and drops
  // `max_pull_batch >= 1` here to model a start rule that forgets a bound.
  //
  // `validNames` is drawn from the powerset of `tuples(pocketKeys, recordKeys)`
  // and filtered to keep the one assumption `PocketKeyValid` needs: if `(p, k)`
  // is valid then `(p, "x")` is valid (since `valid_pocket_key(p)` is
  // `valid_record_name(p, "x")` in the Allium, and a publish of `(p, k)` opens
  // pocket `p`). Any pair `(p, k)` kept in `validNames` has `(p, "x")` in
  // `drawn`, and `(p, "x")` itself passes the filter, so `validNames` always
  // keeps the assumption. Conversely, every subset `R` of
  // `tuples(pocketKeys, recordKeys)` that already satisfies the assumption is a
  // member of the powerset and a fixed point of the filter, so `init` reaches
  // every lawful validity relation (all 125 over `pachinko_walk`'s 3 x 3 keys)
  // with no dead start branch.
  action init = all {
    max_pull_batch >= 1,
    nondet drawn = tuples(pocketKeys, recordKeys).powerset().oneOf()
    validNames' = drawn.filter(n => drawn.contains((n._1, "x"))),
    state' = emptyDeployment,
    fired' = Set(),
    last' = StepInit,
    answer' = NoAnswer,
    prev' = emptyDeployment,
  }

  // A step no rule answers changes nothing.
  action unanswered = all {
    state' = state,
    fired' = Set(),
    answer' = NoAnswer,
  }

  // ---------------------------------------------------------------------------
  // Publish
  // ---------------------------------------------------------------------------

  // Four of the five rules that share the trigger, with disjoint guards. Every
  // Publish rule requires `valid_rank(rank)` first and
  // `valid_record_name(pocket_key, record_key)` second, so a publish with a
  // rank outside the signed 64-bit range (`-2^63` to `2^63 - 1`) is refused as
  // `RankOutOfRange`, and one with a rank in range and an invalid record name
  // is refused as `InvalidRecordName`, each changing nothing
  // (`PublishRefusals`). No rule covers rank = stored rank, so that publish is
  // refused as `EqualRank` and changes nothing, whatever its payload
  // (`PublishRefusals`). No guard reads the payload, so none takes the tag.

  // The signed 64-bit integer rank bound (`valid_rank` in
  // docs/specs/pachinko.allium): -2^63 to 2^63 - 1.
  pure val minRank: int = -9223372036854775808
  pure val maxRank: int = 9223372036854775807

  // An `if`, not a conjunction, so Apalache counts one state invariant when a
  // property calls `valid_rank` under `forall`.
  pure def valid_rank(r: int): bool =
    if (minRank <= r) r <= maxRank else false

  // Every `(pocket_key, record_key)` pair `step` may publish.
  pure val publishNames: Set[(str, str)] = tuples(pocketKeys, recordKeys)

  // The record-name predicates (`valid_record_name` and `valid_pocket_key` in
  // docs/specs/pachinko.allium, decision 0030), read from the rigid relation
  // `validNames` chosen by `init`. `valid_pocket_key(p)` is defined by
  // reference as `valid_record_name(p, "x")`, as in the Allium. Properties
  // (`PublishAnsweredByOneRule`, `PublishRefusals_InvalidRecordName`,
  // `PocketKeyValid`, `RecordNameValid`, `SupersededRecordNameValid`) read
  // `validNames` directly rather than calling either predicate, so a mutant on
  // either cannot carry those properties with it.
  def valid_record_name(p: str, k: str): bool = validNames.contains((p, k))

  def valid_pocket_key(p: str): bool = valid_record_name(p, "x")

  def guard_PublishIntoNewPocket(s: State, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(queue, pocket_key, record_key, rank, payload)
    // requires: valid_rank(rank)
    valid_rank(rank),
    // requires: valid_record_name(pocket_key, record_key)
    valid_record_name(pocket_key, record_key),
    // requires: not exists Pocket{key: pocket_key}
    not(s.pockets.keys().contains(pocket_key)),
  }

  def guard_PublishNewKey(s: State, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(queue, pocket_key, record_key, rank, payload)
    // requires: valid_rank(rank)
    valid_rank(rank),
    // requires: valid_record_name(pocket_key, record_key)
    valid_record_name(pocket_key, record_key),
    // let pocket = Pocket{key: pocket_key}
    // requires: exists pocket
    s.pockets.keys().contains(pocket_key),
    // requires: not exists Record{pocket: pocket, key: record_key}
    not(s.records.keys().contains((pocket_key, record_key))),
  }

  def guard_Supersede(s: State, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(queue, pocket_key, record_key, rank, payload)
    // requires: valid_rank(rank)
    valid_rank(rank),
    // requires: valid_record_name(pocket_key, record_key)
    valid_record_name(pocket_key, record_key),
    // let pocket = Pocket{key: pocket_key}
    // requires: exists pocket
    s.pockets.keys().contains(pocket_key),
    // let record = Record{pocket: pocket, key: record_key}
    // requires: exists record
    s.records.keys().contains((pocket_key, record_key)),
    // requires: rank > record.rank
    rank > s.records.get((pocket_key, record_key)).rank,
    // requires: record.status = queued or (record.status = held and record.deferred_position != null)
    // The first disjunct only: no version is deferred yet.
    s.records.get((pocket_key, record_key)).status == RecordQueued,
  }

  def guard_DropStalePublish(s: State, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(queue, pocket_key, record_key, rank, payload)
    // requires: valid_rank(rank)
    valid_rank(rank),
    // requires: valid_record_name(pocket_key, record_key)
    valid_record_name(pocket_key, record_key),
    // let pocket = Pocket{key: pocket_key}
    // requires: exists pocket
    s.pockets.keys().contains(pocket_key),
    // let record = Record{pocket: pocket, key: record_key}
    // requires: exists record
    s.records.keys().contains((pocket_key, record_key)),
    // requires: rank < record.rank
    rank < s.records.get((pocket_key, record_key)).rank,
  }

  // The payload of a publish: its tag, with the publish's three other
  // arguments.
  pure def payloadOf(tag: str, pocket: str, key: str, rank: int): Payload =
    { tag: tag, pocket: pocket, key: key, rank: rank }

  // The refusal for an unanswered Publish step (`PublishRefusals`):
  // `RankOutOfRange` first, then `InvalidRecordName`, then `EqualRank`;
  // `NoAnswer` for a publish no rule answers that is not a refusal of this
  // contract (`awaitsDeferBehindHeldVersion` before QM07).
  def publishRefusal(s: State, pocket_key: str, record_key: str, rank: int): Answer =
    if (not(valid_rank(rank)))
      RankOutOfRange({ pocket_key: pocket_key, record_key: record_key, rank: rank })
    else if (not(valid_record_name(pocket_key, record_key)))
      InvalidRecordName({ pocket_key: pocket_key, record_key: record_key })
    else if (s.records.keys().contains((pocket_key, record_key))) {
      if (s.records.get((pocket_key, record_key)).rank == rank)
        EqualRank({ pocket_key: pocket_key, record_key: record_key, rank: rank })
      else
        NoAnswer
    } else
      NoAnswer

  action publish(tag: str, pocket: str, key: str, rank: int): bool =
    if (guard_PublishIntoNewPocket(state, pocket, key, rank)) {
      val entered = newAtBack(state, pocket)
      all {
        state' = {
          ...entered,
          records: entered.records.put((pocket, key), {
            rank: rank,
            payload: payloadOf(tag, pocket, key, rank),
            position: entered.next_position,
            status: RecordQueued,
          }),
          next_position: entered.next_position + 1,
        },
        fired' = Set(PublishIntoNewPocket),
        answer' = Published({ pocket_key: pocket, record_key: key, outcome: OutcomeCreated }),
      }
    } else if (guard_PublishNewKey(state, pocket, key, rank)) all {
      state' = {
        ...state,
        records: state.records.put((pocket, key), {
          rank: rank,
          payload: payloadOf(tag, pocket, key, rank),
          position: state.next_position,
          status: RecordQueued,
        }),
        next_position: state.next_position + 1,
      },
      fired' = Set(PublishNewKey),
      answer' = Published({ pocket_key: pocket, record_key: key, outcome: OutcomeNewKey }),
    } else if (guard_Supersede(state, pocket, key, rank)) {
      val record = state.records.get((pocket, key))
      all {
        state' = {
          ...state,
          superseded: state.superseded.append({
            pocket: pocket,
            key: key,
            rank: record.rank,
            payload: record.payload,
            reason: ReasonSuperseded,
          }),
          records: state.records.set((pocket, key), {
            ...record,
            rank: rank,
            payload: payloadOf(tag, pocket, key, rank),
          }),
        },
        fired' = Set(Supersede),
        answer' = Published({ pocket_key: pocket, record_key: key, outcome: OutcomeSuperseded }),
      }
    } else if (guard_DropStalePublish(state, pocket, key, rank)) {
      val stale = {
        pocket: pocket,
        key: key,
        rank: rank,
        payload: payloadOf(tag, pocket, key, rank),
        reason: ReasonStale,
      }
      all {
        state' = { ...state, superseded: state.superseded.append(stale) },
        fired' = Set(DropStalePublish),
        answer' = Published({ pocket_key: pocket, record_key: key, outcome: OutcomeStale }),
      }
    } else all {
      state' = state,
      fired' = Set(),
      answer' = publishRefusal(state, pocket, key, rank),
    }

  // ---------------------------------------------------------------------------
  // Pull
  // ---------------------------------------------------------------------------

  // Lease{consumer: consumer, status: active}: the consumer's active lease, by
  // index. It yields -1 where the consumer has none, and is read only behind
  // `consumer_active_leases(s, consumer).size() > 0`. A fold, as `frontPocket`
  // is.
  pure def activeLease(s: State, consumer: str): int = {
    val active = consumer_active_leases(s, consumer)
    active.fold(-1, (found, lease) => if (active.forall(other => lease <= other)) lease else found)
  }

  pure def guard_PullWithinLease(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(queue, consumer, limit)
    // let lease = Lease{consumer: consumer, status: active}
    // requires: exists lease
    consumer_active_leases(s, consumer).size() > 0,
    // let pocket = lease.pocket
    // requires: pocket.status = leased
    s.pockets.get(s.leases[activeLease(s, consumer)].pocket).status == PocketLeased,
  }

  // new_lease_id(at, last), without `at` (see "Not yet modelled"): the next
  // integer above `last`, keeping every order-only property unchanged without
  // extra nondeterminism. Properties read this only via `guard_PullClaimsFrontPocket`
  // (`FiredMatchesGuards`, `ConsumerIdAcceptedOnFirstUse`), where it always
  // holds; `effect_PullClaimsFrontPocket` checks `state.last_lease_id >
  // prev.last_lease_id` apart from it.
  pure def new_lease_id(last_id: int): int =
    last_id + 1

  pure def guard_PullClaimsFrontPocket(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(queue, consumer, limit)
    // requires: not exists Lease{consumer: consumer, status: active}
    consumer_active_leases(s, consumer).size() == 0,
    // requires: limit >= 1
    limit >= 1,
    // let free = Pockets where status = queued
    // requires: free.count > 0
    queued_pockets(s).size() > 0,
    // let pocket = min_by(free, p => p.position)
    // requires: pocket.status = queued
    s.pockets.get(frontPocket(s)).status == PocketQueued,
    // let lease_id = new_lease_id(at, queue.last_lease_id)
    // requires: lease_id > queue.last_lease_id
    new_lease_id(s.last_lease_id) > s.last_lease_id,
  }

  pure def guard_HoldRecord(s: State, pocket: str, record_key: str): bool = and {
    // when: Handed(pocket, record_key)
    // let record = Record{pocket: pocket, key: record_key}
    // requires: exists record
    s.records.keys().contains((pocket, record_key)),
    // requires: record.status = queued
    s.records.get((pocket, record_key)).status == RecordQueued,
  }

  pure def guard_PullFindsNoPocket(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(queue, consumer, limit)
    // requires: not exists Lease{consumer: consumer, status: active}
    consumer_active_leases(s, consumer).size() == 0,
    // requires: limit >= 1
    limit >= 1,
    // let free = Pockets where status = queued
    // requires: free.count = 0
    queued_pockets(s).size() == 0,
  }

  pure def guard_PullClaimsNothing(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(queue, consumer, limit)
    // requires: not exists Lease{consumer: consumer, status: active}
    consumer_active_leases(s, consumer).size() == 0,
    // requires: limit < 1
    limit < 1,
  }

  // min(a, b): the smaller of two integers.
  pure def min(a: int, b: int): int =
    if (a < b) a else b

  // oldest(records, r => r.position, n): the n records with the smallest
  // position, in that order, by key; all of them when n exceeds their count
  // and none when n is not positive. Each turn takes the record with the
  // smallest position of those left, and one record is the smallest while
  // UniqueRecordPosition holds. No property reads this definition.
  pure def oldest(s: State, records: Set[(str, str)], n: int): List[str] =
    range(0, recordKeys.size()).foldl({ rest: records, batch: List() }, (taking, index) => {
      // The record of `rest` with the smallest position, if `rest` has one.
      val first = taking.rest.fold({ found: false, at: ("", "") }, (best, r) =>
        if (not(best.found) or s.records.get(r).position < s.records.get(best.at).position)
          { found: true, at: r }
        else best)
      if (index < n and first.found)
        { rest: taking.rest.exclude(Set(first.at)), batch: taking.batch.append(first.at._2) }
      else taking
    }).batch

  // HoldRecord, for one Handed(pocket, record_key): the record is held at the
  // rank and payload it has, unsettled, with nothing deferred.
  pure def holdRecord(s: State, pocket: str, record_key: str): State = {
    ...s,
    records: s.records.setBy((pocket, record_key), r => {
      ...r,
      status: RecordHeld({ held_rank: r.rank, held_payload: r.payload, mark: MarkUnsettled, deferred_position: NothingDeferred }),
    }),
  }

  // A chain of rules that answer one trigger each: the state it reached, and
  // whether the rule answered any.
  type Chain = { reached: State, answered: bool }

  // The Handed chain of a pull: HoldRecord answers each Handed in the batch's
  // order, its guard read in the state the chain has reached.
  pure def handed(s: State, pocket: str, batch: List[str]): Chain =
    batch.foldl({ reached: s, answered: false }, (chain, record_key) =>
      if (guard_HoldRecord(chain.reached, pocket, record_key))
        { reached: holdRecord(chain.reached, pocket, record_key), answered: true }
      else chain)

  // The batch as `answer` carries it: each record's key, with the rank and
  // the payload it is handed out with.
  pure def handedOut(s: State, pocket: str, batch: List[str]): List[HandedRecord] =
    batch.foldl(List(), (records, record_key) => records.append({
      key: record_key,
      held_rank: s.records.get((pocket, record_key)).rank,
      held_payload: s.records.get((pocket, record_key)).payload,
    }))

  // The four pull rules have disjoint guards, so the order they are tried in
  // says nothing.
  action pull(consumer: str, limit: int): bool =
    if (guard_PullClaimsFrontPocket(state, consumer, limit)) {
      val pocket = frontPocket(state)
      val batch = oldest(state, queued_records(state, pocket), min(limit, max_pull_batch))
      val lease_id = new_lease_id(state.last_lease_id)
      val claimed = {
        ...state,
        last_lease_id: lease_id,
        leases: state.leases.append({ id: lease_id, pocket: pocket, consumer: consumer, status: LeaseActive }),
        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
      }
      val chain = handed(claimed, pocket, batch)
      all {
        state' = chain.reached,
        fired' = Set(PullClaimsFrontPocket).union(if (chain.answered) Set(HoldRecord) else Set()),
        answer' = Batch({
          consumer: consumer,
          lease: lease_id,
          pocket: pocket,
          records: handedOut(state, pocket, batch),
        }),
      }
    } else if (guard_PullFindsNoPocket(state, consumer, limit)) all {
      state' = state,
      fired' = Set(PullFindsNoPocket),
      answer' = NoPocketAvailable({ consumer: consumer }),
    } else if (guard_PullClaimsNothing(state, consumer, limit)) all {
      state' = state,
      fired' = Set(PullClaimsNothing),
      answer' = NothingClaimed({ consumer: consumer }),
    } else if (guard_PullWithinLease(state, consumer, limit)) {
      val lease = activeLease(state, consumer)
      val pocket = state.leases[lease].pocket
      val batch = oldest(state, queued_records(state, pocket), min(limit, max_pull_batch))
      // `lease.expires_at = at + config.lease_ttl` and `queue.latest = at` are
      // not written yet: the model has no clock.
      val chain = handed(state, pocket, batch)
      all {
        state' = chain.reached,
        fired' = Set(PullWithinLease).union(if (chain.answered) Set(HoldRecord) else Set()),
        answer' = Batch({
          consumer: consumer,
          lease: state.leases[lease].id,
          pocket: pocket,
          records: handedOut(state, pocket, batch),
        }),
      }
    } else unanswered

  // ---------------------------------------------------------------------------
  // Renew and release
  // ---------------------------------------------------------------------------

  // Lease{id: lease_id}: the index of the lease in `s.leases` with that id, or
  // -1 when none has it. A fold, not `chooseSome` (see `frontPocket`).
  pure def leaseById(s: State, lease_id: int): int =
    s.leases.indices().fold(-1, (found, i) =>
      if (s.leases[i].id == lease_id and (found == -1 or i < found)) i else found)

  pure def guard_ReleaseRequeuesPocket(s: State, consumer: str, lease_id: int): bool = {
    // when: Release(queue, consumer, lease_id)
    // let lease = Lease{id: lease_id}
    val lease = leaseById(s, lease_id)
    // requires: exists lease
    if (0 <= lease and lease < s.leases.length()) and {
      // requires: lease.status = active
      s.leases[lease].status == LeaseActive,
      // requires: lease.consumer = consumer
      s.leases[lease].consumer == consumer,
      // let pocket = lease.pocket
      // requires: pocket.status = leased
      s.pockets.get(s.leases[lease].pocket).status == PocketLeased,
      // requires: pocket.records.count > pocket.ending_records.count
      pocket_records(s, s.leases[lease].pocket).size() > ending_records(s, s.leases[lease].pocket).size(),
    } else false
  }

  // The refusal for an unanswered Release step (`LeaseActionRefusals`):
  // `LeaseNotActive` first (no active lease has `lease_id`: never issued or
  // ended), then `LeaseNotYours` (an active lease has `lease_id` and it is
  // another consumer's); `NoAnswer` for the unreachable restatement fallbacks.
  pure def releaseRefusal(s: State, consumer: str, lease_id: int): Answer = {
    val lease = leaseById(s, lease_id)
    if (0 <= lease and lease < s.leases.length()) {
      if (s.leases[lease].status != LeaseActive)
        LeaseNotActive({ consumer: consumer, lease: lease_id })
      else if (s.leases[lease].consumer != consumer)
        LeaseNotYours({ consumer: consumer, lease: lease_id })
      else
        NoAnswer
    } else
      LeaseNotActive({ consumer: consumer, lease: lease_id })
  }

  action release(consumer: str, lease_id: int): bool =
    if (guard_ReleaseRequeuesPocket(state, consumer, lease_id)) {
      val lease = leaseById(state, lease_id)
      val pocket = state.leases[lease].pocket
      val ended = {
        ...state,
        leases: state.leases.replaceAt(lease, { ...state.leases[lease], status: LeaseReleased }),
        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketQueued }),
      }
      val chain = freed(state, atBack(ended, pocket), lease)
      all {
        state' = chain.reached,
        fired' = Set(ReleaseRequeuesPocket).union(if (chain.answered) Set(RequeueUnsettledRecord) else Set()),
        answer' = Released({ consumer: consumer, lease: lease_id, pocket: FateQueued }),
      }
    } else all {
      state' = state,
      fired' = Set(),
      answer' = releaseRefusal(state, consumer, lease_id),
    }

  // ---------------------------------------------------------------------------
  // Lease end
  // ---------------------------------------------------------------------------

  // One of the six rules that answer Freed, the first row of the Allium's
  // table: an unsettled held version with nothing deferred behind it.

  pure def guard_RequeueUnsettledRecord(s: State, lease: int, record_key: str): bool = and {
    // when: Freed(lease, record_key, ended_at)
    // let record = Record{pocket: lease.pocket, key: record_key}
    // requires: exists record
    s.records.keys().contains((s.leases[lease].pocket, record_key)),
    // requires: record.status = held
    // requires: record.mark = unsettled
    // requires: record.deferred_position = null
    match s.records.get((s.leases[lease].pocket, record_key)).status {
      | RecordHeld(held) => and { held.mark == MarkUnsettled, held.deferred_position == NothingDeferred }
      | RecordQueued => false
    },
  }

  // RequeueUnsettledRecord, for one Freed(lease, record_key, ended_at): the
  // record is queued, and keeps its rank, its payload and its position.
  pure def requeueUnsettledRecord(s: State, lease: int, record_key: str): State = {
    ...s,
    records: s.records.setBy((s.leases[lease].pocket, record_key), r => { ...r, status: RecordQueued }),
  }

  // The Freed chain of a lease's end, from the state `ended` in which the
  // lease has ended: one Freed for each record of the held set the lease had
  // in `s`, each answered in the state the chain has reached.
  pure def freed(s: State, ended: State, lease: int): Chain =
    held_records(s, s.leases[lease].pocket).fold({ reached: ended, answered: false }, (chain, r) =>
      if (guard_RequeueUnsettledRecord(chain.reached, lease, r._2))
        { reached: requeueUnsettledRecord(chain.reached, lease, r._2), answered: true }
      else chain)

  // ---------------------------------------------------------------------------
  // Steps
  // ---------------------------------------------------------------------------

  // Every action over the whole of its domains, whatever the state holds, in an
  // instance that leaves no domain empty: every argument is chosen before any
  // action, so an empty set leaves no step at all. A publish's `(pocket, key)`
  // pair is drawn from `publishNames` (`tuples(pocketKeys, recordKeys)`). The
  // lease id is chosen from the ids of every lease in `state.leases` (active
  // and ended) and one id never granted (`state.last_lease_id + 1`, guaranteed
  // not a member of `state.leases` by `LeaseIdsBelowLast`, so it stands for
  // every id never granted). `step` keeps the rigid validity relation
  // `validNames` unchanged and writes `last` from the arguments it chose, and
  // `prev`; no action writes any of the three. `release` comes first in `any`:
  // in its default mode, the pinned Apalache checks each invariant after each
  // transition in turn in this order, reaching `qm23-release-frees-other-leases`'s
  // step-5 fault sooner (helping a counterexample, not a pass). The choice reaches
  // the same states with the same verdict in any order; gate 21 pins it (decision 0031).
  action step = {
    nondet tag = payloadTags.oneOf()
    nondet consumer = consumerIds.oneOf()
    nondet name = publishNames.oneOf()
    val pocket = name._1
    val key = name._2
    nondet rank = ranks.oneOf()
    nondet limit = pullLimits.oneOf()
    nondet lease_index = state.leases.indices().union(Set(state.leases.length())).oneOf()
    val lease = if (lease_index < state.leases.length()) state.leases[lease_index].id else state.last_lease_id + 1
    all { validNames' = validNames, any {
      all { release(consumer, lease), last' = StepRelease({ consumer: consumer, lease: lease }), prev' = state },
      all { publish(tag, pocket, key, rank), last' = StepPublish({ tag: tag, pocket: pocket, key: key, rank: rank }), prev' = state },
      all { pull(consumer, limit), last' = StepPull({ consumer: consumer, limit: limit }), prev' = state },
    } }
  }

  // ---------------------------------------------------------------------------
  // Invariants
  // ---------------------------------------------------------------------------

  // Pocket: status = leased implies active_leases.count = 1
  val LeasedHasOneActiveLease =
    state.pockets.keys().forall(p =>
      state.pockets.get(p).status == PocketLeased implies pocket_active_leases(state, p).size() == 1)

  // Pocket: status != leased implies active_leases.count = 0
  val UnleasedHasNoActiveLease =
    state.pockets.keys().forall(p =>
      state.pockets.get(p).status != PocketLeased implies pocket_active_leases(state, p).size() == 0)

  // Record: valid_rank(rank)
  val RecordRankInRange =
    state.records.keys().forall(r => valid_rank(state.records.get(r).rank))

  // Record: status = held implies valid_rank(held_rank)
  val HeldRankInRange =
    state.records.keys().forall(r =>
      match state.records.get(r).status {
        | RecordHeld(held) => valid_rank(held.held_rank)
        | RecordQueued => true
      })

  // Record: status = held implies held_rank <= rank
  val HeldVersionNotNewer =
    state.records.keys().forall(r =>
      match state.records.get(r).status {
        | RecordHeld(held) => held.held_rank <= state.records.get(r).rank
        | RecordQueued => true
      })

  // Record: status = held and deferred_position = null implies held_payload = payload
  val HeldCopiesAgree =
    state.records.keys().forall(r =>
      match state.records.get(r).status {
        | RecordHeld(held) => held.deferred_position == NothingDeferred implies held.held_payload == state.records.get(r).payload
        | RecordQueued => true
      })

  // SupersededRecord: valid_rank(rank)
  // DeadLetterRankInRange is not modelled yet: the model has no dead-letter
  // queue (see "Not yet modelled").
  val SupersededRankInRange =
    state.superseded.indices().forall(i => valid_rank(state.superseded[i].rank))

  // Queues.count > 0 implies config.max_pull_batch >= 1
  // Every reachable state of the model is a started deployment (`init` is a
  // successful `StartDeployment`), so the implication holds over the constant
  // in every state (decision 0022).
  val PullBatchPositive =
    max_pull_batch >= 1

  // for a in Leases: for b in Leases: a != b implies a.id != b.id
  val UniqueLeaseId =
    state.leases.indices().forall(a => state.leases.indices().forall(b =>
      a != b implies state.leases[a].id != state.leases[b].id))

  // for l in Leases: l.id <= queue.last_lease_id
  val LeaseIdsBelowLast =
    state.leases.indices().forall(l => state.leases[l].id <= state.last_lease_id)

  // for a in Pockets: for b in Pockets: a != b implies a.key != b.key
  // True by representation: a pocket is named by its key (decision 0022).
  val OnePocketPerKey =
    state.pockets.keys().forall(a => state.pockets.keys().forall(b => a != b implies a != b))

  // for a in Records: for b in Records: a != b and a.pocket = b.pocket implies a.key != b.key
  // True by representation: a record is the one slot its key has in its pocket
  // (decision 0022).
  val OneRecordPerKeyPerPocket =
    state.records.keys().forall(a => state.records.keys().forall(b =>
      (a != b and a._1 == b._1) implies a._2 != b._2))

  // for a in Leases: for b in Leases:
  //   a != b and a.status = active and b.status = active implies a.pocket != b.pocket
  val OneActiveLeasePerPocket =
    state.leases.indices().forall(a => state.leases.indices().forall(b =>
      (a != b and state.leases[a].status == LeaseActive and state.leases[b].status == LeaseActive)
        implies state.leases[a].pocket != state.leases[b].pocket))

  // for a in Leases: for b in Leases:
  //   a != b and a.status = active and b.status = active implies a.consumer != b.consumer
  val OneActiveLeasePerConsumer =
    state.leases.indices().forall(a => state.leases.indices().forall(b =>
      (a != b and state.leases[a].status == LeaseActive and state.leases[b].status == LeaseActive)
        implies state.leases[a].consumer != state.leases[b].consumer))

  // for r in Records: r.status = held implies r.pocket.status = leased
  val OutstandingOnlyWhileLeased =
    state.records.keys().forall(r =>
      match state.records.get(r).status {
        | RecordHeld(held) => state.pockets.get(r._1).status == PocketLeased
        | RecordQueued => true
      })

  // for a in Pockets: for b in Pockets:
  //   a != b and a.status in {queued, leased} and b.status in {queued, leased}
  //     implies a.position != b.position
  val UniquePocketPosition =
    state.pockets.keys().forall(a => state.pockets.keys().forall(b =>
      (and {
        a != b,
        state.pockets.get(a).status.in(Set(PocketQueued, PocketLeased)),
        state.pockets.get(b).status.in(Set(PocketQueued, PocketLeased)),
      }) implies state.pockets.get(a).position != state.pockets.get(b).position))

  // for a in Records: for b in Records: a != b implies a.position != b.position
  val UniqueRecordPosition =
    state.records.keys().forall(a => state.records.keys().forall(b =>
      a != b implies state.records.get(a).position != state.records.get(b).position))

  // for p in Pockets: p.status in {queued, leased} implies p.position < queue.next_position
  // With it, the field's "when status = queued | leased", which the Allium's
  // checker keeps and Quint's does not: a queued or a leased pocket has a
  // position, and an idle or a parked one has none.
  val PocketPositionsBelowNext =
    state.pockets.keys().forall(p =>
      match state.pockets.get(p).position {
        | PositionAt(at) => state.pockets.get(p).status.in(Set(PocketQueued, PocketLeased)) and at < state.next_position
        | NoPosition => state.pockets.get(p).status.in(Set(PocketIdle, PocketParked))
      })

  // for r in Records: r.position < queue.next_position
  val RecordPositionsBelowNext =
    state.records.keys().forall(r => state.records.get(r).position < state.next_position)

  // ---------------------------------------------------------------------------
  // Effects
  // ---------------------------------------------------------------------------

  // Each is the Allium's `ensures`, between `prev` and the state, written from
  // the Allium a second time and apart from the action, with its frame. A
  // `created` is read as: absent in `prev`, and present in the state as the
  // rule says.

  val effect_PublishIntoNewPocket = fired.contains(PublishIntoNewPocket) implies
    match last {
      | StepPublish(taken) => and {
          // let pocket_position = queue.next_position
          // ensures: Pocket.created(key: pocket_key, status: queued, position: pocket_position)
          // `consecutive_expiries: 0` is not written yet: the field is not modelled.
          not(prev.pockets.keys().contains(taken.pocket)),
          state.pockets == prev.pockets.put(taken.pocket, { status: PocketQueued, position: PositionAt(prev.next_position) }),
          // let record_position = queue.next_position + 1
          // ensures: Record.created(pocket: Pocket{key: pocket_key}, key: record_key, rank: rank,
          //   payload: payload, position: record_position, status: queued)
          not(prev.records.keys().contains((taken.pocket, taken.key))),
          state.records == prev.records.put((taken.pocket, taken.key), {
            rank: taken.rank,
            payload: { tag: taken.tag, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.next_position + 1,
            status: RecordQueued,
          }),
          // ensures: queue.next_position = record_position + 1
          state.next_position == prev.next_position + 1 + 1,
          // Frame.
          state.last_lease_id == prev.last_lease_id,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          // ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.created)
          answer == Published({ pocket_key: taken.pocket, record_key: taken.key, outcome: OutcomeCreated }),
        }
      | _ => false
    }

  val effect_PublishNewKey = fired.contains(PublishNewKey) implies
    match last {
      | StepPublish(taken) => and {
          // let pocket = Pocket{key: pocket_key}
          // The pocket the record is created in is one `prev` holds.
          prev.pockets.keys().contains(taken.pocket),
          // let position = queue.next_position
          // ensures: Record.created(pocket: pocket, key: record_key, rank: rank, payload: payload,
          //   position: position, status: queued)
          not(prev.records.keys().contains((taken.pocket, taken.key))),
          state.records == prev.records.put((taken.pocket, taken.key), {
            rank: taken.rank,
            payload: { tag: taken.tag, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.next_position,
            status: RecordQueued,
          }),
          // ensures: queue.next_position = position + 1
          state.next_position == prev.next_position + 1,
          // ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
          // No rule answers it yet: no pocket is idle or parked.
          // Frame.
          state.last_lease_id == prev.last_lease_id,
          state.pockets == prev.pockets,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          // ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.new_key)
          answer == Published({ pocket_key: taken.pocket, record_key: taken.key, outcome: OutcomeNewKey }),
        }
      | _ => false
    }

  val effect_Supersede = fired.contains(Supersede) implies
    match last {
      | StepPublish(taken) => and {
          // let record = Record{pocket: pocket, key: record_key}
          prev.records.keys().contains((taken.pocket, taken.key)),
          // let old_rank = record.rank
          // let old_payload = record.payload
          // ensures: SupersededRecord.created(pocket: pocket, key: record_key, rank: old_rank,
          //   payload: old_payload, reason: superseded)
          // `shed_at: at`, `expires_at: at + config.superseded_ttl` and
          // `ensures: queue.latest = at` are not written yet: the model has no
          // clock.
          state.superseded == prev.superseded.append({
            pocket: taken.pocket,
            key: taken.key,
            rank: prev.records.get((taken.pocket, taken.key)).rank,
            payload: prev.records.get((taken.pocket, taken.key)).payload,
            reason: ReasonSuperseded,
          }),
          // ensures: record.rank = rank
          // ensures: record.payload = payload
          // "A supersede changes rank and payload and leaves position alone":
          // the record's position and status are `prev`'s.
          state.records == prev.records.set((taken.pocket, taken.key), {
            rank: taken.rank,
            payload: { tag: taken.tag, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.records.get((taken.pocket, taken.key)).position,
            status: prev.records.get((taken.pocket, taken.key)).status,
          }),
          // ensures: PocketTouched(queue: queue, pocket_key: pocket_key)
          // No rule answers it yet: no pocket is idle or parked.
          // Frame.
          state.next_position == prev.next_position,
          state.last_lease_id == prev.last_lease_id,
          state.pockets == prev.pockets,
          state.leases == prev.leases,
          // ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.superseded)
          answer == Published({ pocket_key: taken.pocket, record_key: taken.key, outcome: OutcomeSuperseded }),
        }
      | _ => false
    }

  val effect_DropStalePublish = fired.contains(DropStalePublish) implies
    match last {
      | StepPublish(taken) => and {
          // ensures: SupersededRecord.created(pocket: pocket, key: record_key, rank: rank,
          //   payload: payload, reason: stale)
          // `shed_at: at`, `expires_at: at + config.superseded_ttl` and
          // `ensures: queue.latest = at` are not written yet: the model has no
          // clock.
          state.superseded == prev.superseded.append({
            pocket: taken.pocket,
            key: taken.key,
            rank: taken.rank,
            payload: { tag: taken.tag, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            reason: ReasonStale,
          }),
          // "A stale publish changes no record and does not touch the pocket".
          state.records == prev.records,
          state.pockets == prev.pockets,
          state.next_position == prev.next_position,
          // Frame.
          state.last_lease_id == prev.last_lease_id,
          state.leases == prev.leases,
          // ensures: Published(pocket_key: pocket_key, record_key: record_key, outcome: PublishOutcome.stale)
          answer == Published({ pocket_key: taken.pocket, record_key: taken.key, outcome: OutcomeStale }),
        }
      | _ => false
    }

  // Whether the state has the record `r`, held. For the properties: no action
  // reads it.
  pure def holds(s: State, r: (str, str)): bool =
    if (s.records.keys().contains(r))
      match s.records.get(r).status {
        | RecordHeld(held) => true
        | RecordQueued => false
      }
    else false

  // What a pull at `limit` hands out of `pocket`, said of the state before it.
  // OldestFirst reads it, and so does the batch of each pull rule's effect. It
  // is written from the Allium's black box and from the guarantee, and reads
  // no definition the pull's action reads: not `oldest`, `min` or
  // `queued_records`.
  pure def isOldestBatch(before: State, pocket: str, limit: int, records: List[HandedRecord]): bool = {
    // pocket.queued_records
    val queued = before.records.keys().filter(r => r._1 == pocket and before.records.get(r).status == RecordQueued)
    val chosen = queued.filter(r => records.indices().exists(i => records[i].key == r._2))
    if (limit <= 0)
      // Inside a held lease a limit below 1 yields an empty batch.
      records.length() == 0
    else and {
      // "never more than max_pull_batch and never more than limit", and "all
      // of them when n exceeds their count": as many as the least of the
      // limit, max_pull_batch and the count of the queued records.
      records.length() <= limit,
      records.length() <= max_pull_batch,
      records.length() <= queued.size(),
      or { records.length() == limit, records.length() == max_pull_batch, records.length() == queued.size() },
      // Each is a queued record of the pocket, at the rank and the payload it
      // had.
      records.indices().forall(i =>
        if (queued.contains((pocket, records[i].key))) and {
          records[i].held_rank == before.records.get((pocket, records[i].key)).rank,
          records[i].held_payload == before.records.get((pocket, records[i].key)).payload,
        } else false),
      // "in that order": positions rise along the batch.
      records.indices().forall(i => records.indices().forall(j =>
        (and { i < j, queued.contains((pocket, records[i].key)), queued.contains((pocket, records[j].key)) }) implies
          before.records.get((pocket, records[i].key)).position < before.records.get((pocket, records[j].key)).position)),
      // "the queued records with the smallest position": a queued record
      // outside the batch is behind every record in it.
      queued.forall(q => not(chosen.contains(q)) implies
        chosen.forall(c => before.records.get(q).position > before.records.get(c).position)),
    }
  }

  // The frame of a pull's Handed chain: no record comes or goes, and a record
  // outside the batch is as it was. HoldRecord's effect says what becomes of
  // a record in it.
  def onlyBatchRecordsChange(pocket: str, records: List[HandedRecord]): bool = and {
    state.records.keys() == prev.records.keys(),
    prev.records.keys().forall(r => or {
      r._1 == pocket and records.indices().exists(i => records[i].key == r._2),
      state.records.get(r) == prev.records.get(r),
    }),
  }

  val effect_PullWithinLease = fired.contains(PullWithinLease) implies
    match last {
      | StepPull(taken) =>
          match answer {
            // ensures: Batch(consumer: consumer, lease: lease, pocket: pocket, expires_at, records: batch)
            // Whatever the batch holds, an empty one included; `expires_at` is
            // not carried yet (no clock, QM09).
            | Batch(batch) => and {
                batch.consumer == taken.consumer,
                // let lease = Lease{consumer: consumer, status: active}
                // let pocket = lease.pocket
                prev.leases.indices().exists(l => and {
                  prev.leases[l].id == batch.lease,
                  prev.leases[l].consumer == taken.consumer,
                  prev.leases[l].status == LeaseActive,
                  batch.pocket == prev.leases[l].pocket,
                }),
                // let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
                isOldestBatch(prev, batch.pocket, taken.limit, batch.records),
                // ensures: for record in batch: Handed(pocket: pocket, record_key: record.key)
                // Each record of the batch was queued, so HoldRecord answers
                // its Handed: a batch with a record has HoldRecord in `fired`.
                // Said from the ghosts, through no `guard_` definition.
                (batch.records.length() > 0) implies fired.contains(HoldRecord),
                onlyBatchRecordsChange(batch.pocket, batch.records),
                // ensures: lease.expires_at = at + config.lease_ttl
                // ensures: queue.latest = at
                // Not written yet: the model has no clock.
                // Frame.
                state.next_position == prev.next_position,
                state.last_lease_id == prev.last_lease_id,
                state.pockets == prev.pockets,
                state.superseded == prev.superseded,
                state.leases == prev.leases,
              }
            | _ => false
          }
      | _ => false
    }

  val effect_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket) implies
    match last {
      | StepPull(taken) =>
          match answer {
            // ensures: Batch(consumer, lease: Lease{id: lease_id}, pocket, expires_at, records: batch)
            // `expires_at` is not carried yet (no clock, QM09).
            | Batch(batch) => {
                // let free = Pockets where status = queued
                val free = prev.pockets.keys().filter(p => prev.pockets.get(p).status == PocketQueued)
                and {
                  // requires: limit >= 1
                  taken.limit >= 1,
                  // let pocket = min_by(free, p => p.position)
                  free.contains(batch.pocket),
                  match prev.pockets.get(batch.pocket).position {
                    | PositionAt(at) => free.forall(other =>
                        match prev.pockets.get(other).position {
                          | PositionAt(behind) => at <= behind
                          | NoPosition => false
                        })
                    | NoPosition => false
                  },
                  // let lease_id = new_lease_id(at, queue.last_lease_id)
                  // requires: lease_id > queue.last_lease_id
                  // ensures: Lease.created(id: lease_id, pocket: pocket, consumer: consumer, status: active)
                  // `granted_at: at`, `expires_at: at + config.lease_ttl` and
                  // `ensures: queue.latest = at` are not written yet: the model
                  // has no clock.
                  // ensures: queue.last_lease_id = lease_id
                  state.last_lease_id > prev.last_lease_id,
                  state.leases == prev.leases.append({ id: state.last_lease_id, pocket: batch.pocket, consumer: taken.consumer, status: LeaseActive }),
                  // ensures: pocket.status = leased
                  state.pockets == prev.pockets.set(batch.pocket, { ...prev.pockets.get(batch.pocket), status: PocketLeased }),
                  batch.consumer == taken.consumer,
                  // The batch names the newly created lease by its id.
                  batch.lease == state.last_lease_id,
                  // let batch = oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch))
                  isOldestBatch(prev, batch.pocket, taken.limit, batch.records),
                  // ensures: for record in batch: Handed(pocket: pocket, record_key: record.key)
                  // Each record of the batch was queued, so HoldRecord answers
                  // its Handed: a batch with a record has HoldRecord in `fired`.
                  // Said from the ghosts, through no `guard_` definition.
                  (batch.records.length() > 0) implies fired.contains(HoldRecord),
                  onlyBatchRecordsChange(batch.pocket, batch.records),
                  // Frame.
                  state.next_position == prev.next_position,
                  state.superseded == prev.superseded,
                }
              }
            | _ => false
          }
      | _ => false
    }

  val effect_HoldRecord = fired.contains(HoldRecord) implies
    match last {
      | StepPull(taken) =>
          match answer {
            // One Handed(pocket, record_key) for each record of the batch.
            | Batch(batch) => batch.records.indices().forall(i => {
                // let record = Record{pocket: pocket, key: record_key}
                val r = (batch.pocket, batch.records[i].key)
                if (prev.records.keys().contains(r) and state.records.keys().contains(r))
                  state.records.get(r) == {
                    rank: prev.records.get(r).rank,
                    payload: prev.records.get(r).payload,
                    position: prev.records.get(r).position,
                    // ensures: record.status = held
                    // ensures: record.held_rank = record.rank
                    // ensures: record.held_payload = record.payload
                    // ensures: record.mark = unsettled
                    // ensures: record.deferred_position = null
                    // `nacked_at = null` is not written yet: the model has no clock.
                    status: RecordHeld({
                      held_rank: prev.records.get(r).rank,
                      held_payload: prev.records.get(r).payload,
                      mark: MarkUnsettled,
                      deferred_position: NothingDeferred,
                    }),
                  }
                else false
              })
            | _ => false
          }
      | _ => false
    }

  val effect_PullFindsNoPocket = fired.contains(PullFindsNoPocket) implies
    match last {
      | StepPull(taken) => and {
          // requires: limit >= 1
          taken.limit >= 1,
          // let free = Pockets where status = queued
          // requires: free.count = 0
          // Read from `prev`, through no definition the pull reads.
          prev.pockets.keys().forall(p => prev.pockets.get(p).status != PocketQueued),
          // ensures: NoPocketAvailable(consumer: consumer)
          answer == NoPocketAvailable({ consumer: taken.consumer }),
          // Frame: the rule writes nothing.
          state == prev,
        }
      | _ => false
    }

  val effect_PullClaimsNothing = fired.contains(PullClaimsNothing) implies
    match last {
      | StepPull(taken) => and {
          // requires: not exists Lease{consumer: consumer, status: active}
          // requires: limit < 1
          // Read from `prev` and `taken`, through no definition the pull reads.
          prev.leases.indices().forall(l =>
            not(prev.leases[l].consumer == taken.consumer and prev.leases[l].status == LeaseActive)),
          taken.limit < 1,
          // ensures: NothingClaimed(consumer: consumer)
          answer == NothingClaimed({ consumer: taken.consumer }),
          // Frame: the rule writes nothing.
          state == prev,
        }
      | _ => false
    }

  val effect_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket) implies
    match last {
      | StepRelease(taken) =>
          // let lease = Lease{id: lease_id}
          // requires: exists lease
          prev.leases.indices().exists(l => and {
            prev.leases[l].id == taken.lease,
            // ensures: lease.status = released
            // `lease.ended_at = at` and `ensures: queue.latest = at` are not
            // written yet: the model has no clock.
            state.leases == prev.leases.replaceAt(l, { ...prev.leases[l], status: LeaseReleased }),
            // let pocket = lease.pocket
            // let position = queue.next_position
            // ensures: pocket.status = queued
            // ensures: pocket.position = position
            // `pocket.consecutive_expiries = 0` is not written yet: the field is not modelled.
            state.pockets == prev.pockets.set(prev.leases[l].pocket, { status: PocketQueued, position: PositionAt(prev.next_position) }),
            // ensures: queue.next_position = position + 1
            state.next_position == prev.next_position + 1,
            // ensures: for record in pocket.held_records: Freed(lease: lease, record_key: record.key, ended_at: at)
            // The rules that answer Freed say what becomes of a held record.
            // Frame: no record comes or goes, and a record that was not held
            // in the pocket is as it was.
            state.records.keys() == prev.records.keys(),
            prev.records.keys().forall(r => or {
              r._1 == prev.leases[l].pocket and holds(prev, r),
              state.records.get(r) == prev.records.get(r),
            }),
            // A record of the pocket that was held, unsettled and with nothing
            // deferred has its Freed answered by RequeueUnsettledRecord: a
            // release of such a record has that rule in `fired`. Said from
            // `prev` and the ghosts, through no `guard_` definition.
            prev.records.keys().exists(r => and {
              r._1 == prev.leases[l].pocket,
              match prev.records.get(r).status {
                | RecordHeld(held) => and { held.mark == MarkUnsettled, held.deferred_position == NothingDeferred }
                | RecordQueued => false
              },
            }) implies fired.contains(RequeueUnsettledRecord),
            // Frame.
            state.last_lease_id == prev.last_lease_id,
            state.superseded == prev.superseded,
            // ensures: Released(consumer: consumer, lease: lease, pocket: PocketFate.queued)
            answer == Released({ consumer: taken.consumer, lease: taken.lease, pocket: FateQueued }),
          })
      | _ => false
    }

  val effect_RequeueUnsettledRecord = fired.contains(RequeueUnsettledRecord) implies
    match last {
      | StepRelease(taken) =>
          // let lease = Lease{id: lease_id}
          // requires: exists lease
          prev.leases.indices().exists(l => and {
            prev.leases[l].id == taken.lease,
            // One Freed(lease, record_key, ended_at) for each record of the
            // lease's pocket that was held, unsettled and with nothing deferred:
            // the first row of the Allium's table, "queued, same position".
            prev.records.keys().forall(r => r._1 == prev.leases[l].pocket implies
              match prev.records.get(r).status {
                | RecordHeld(held) => (held.mark == MarkUnsettled and held.deferred_position == NothingDeferred) implies
                    (if (state.records.keys().contains(r))
                      state.records.get(r) == {
                        rank: prev.records.get(r).rank,
                        payload: prev.records.get(r).payload,
                        position: prev.records.get(r).position,
                        // ensures: record.status = queued
                        // ensures: record.held_rank = null
                        // ensures: record.held_payload = null
                        // ensures: record.mark = null
                        // ensures: record.deferred_position = null
                        // A queued record has none of the four.
                        // `nacked_at = null` is not written yet: the model has no clock.
                        status: RecordQueued,
                      }
                    else false)
                | RecordQueued => true
              }),
          })
      | _ => false
    }

  // ---------------------------------------------------------------------------
  // The labels
  // ---------------------------------------------------------------------------

  // Whether `rule` answers the step `taken` in the state `s`.
  def answers(rule: Rule, s: State, taken: Step): bool =
    match taken {
      | StepInit => false
      | StepPublish(p) => or {
          rule == PublishIntoNewPocket and guard_PublishIntoNewPocket(s, p.pocket, p.key, p.rank),
          rule == PublishNewKey and guard_PublishNewKey(s, p.pocket, p.key, p.rank),
          rule == Supersede and guard_Supersede(s, p.pocket, p.key, p.rank),
          rule == DropStalePublish and guard_DropStalePublish(s, p.pocket, p.key, p.rank),
        }
      | StepPull(p) => or {
          rule == PullWithinLease and guard_PullWithinLease(s, p.consumer, p.limit),
          rule == PullClaimsFrontPocket and guard_PullClaimsFrontPocket(s, p.consumer, p.limit),
          rule == PullFindsNoPocket and guard_PullFindsNoPocket(s, p.consumer, p.limit),
          rule == PullClaimsNothing and guard_PullClaimsNothing(s, p.consumer, p.limit),
        }
      | StepRelease(r) =>
          rule == ReleaseRequeuesPocket and guard_ReleaseRequeuesPocket(s, r.consumer, r.lease)
    }

  // Every rule the model has. A change that adds a variant to `Rule` adds it
  // here: `FiredMatchesGuards` fails if `fired` holds a rule this set lacks.
  pure val rules: Set[Rule] = Set(
    PublishIntoNewPocket, PublishNewKey, Supersede, DropStalePublish,
    PullWithinLease, PullClaimsFrontPocket, HoldRecord, PullFindsNoPocket,
    PullClaimsNothing, ReleaseRequeuesPocket, RequeueUnsettledRecord
  )

  // Whether `rule` answered a trigger that a rule of the step emitted. Such a
  // trigger is not in `last`. A chained rule fires exactly when the rule that
  // emits its trigger fired and its own guard held for one of the arguments
  // emitted. Each such record is as it was in `prev` when its turn comes,
  // since the chain's earlier links wrote only other records, so the guard is
  // read in `prev`.
  def chained(rule: Rule): bool = or {
    // HoldRecord answers Handed(pocket, record_key), which the two pull rules
    // emit for each record of the batch.
    and {
      rule == HoldRecord,
      fired.contains(PullWithinLease) or fired.contains(PullClaimsFrontPocket),
      match answer {
        | Batch(batch) => batch.records.indices().exists(i => guard_HoldRecord(prev, batch.pocket, batch.records[i].key))
        | _ => false
      },
    },
    // RequeueUnsettledRecord answers Freed(lease, record_key, ended_at), which
    // ReleaseRequeuesPocket emits for each record of pocket.held_records.
    and {
      rule == RequeueUnsettledRecord,
      fired.contains(ReleaseRequeuesPocket),
      match last {
        | StepRelease(taken) => {
            val lease = leaseById(prev, taken.lease)
            if (0 <= lease and lease < prev.leases.length())
              held_records(prev, prev.leases[lease].pocket).exists(r => guard_RequeueUnsettledRecord(prev, lease, r._2))
            else false
          }
        | _ => false
      },
    },
  }

  // `fired` holds exactly the rules whose guard held, in `prev`, for the step
  // `last` names or for a trigger a rule of that step emitted.
  val FiredMatchesGuards =
    if (fired.subseteq(rules)) rules.forall(rule => fired.contains(rule) iff (answers(rule, prev, last) or chained(rule))) else false

  // The publish DeferBehindHeldVersion answers: valid_rank, valid_record_name
  // (already implied by membership in `s.records`), above the stored rank,
  // onto a held record with nothing deferred. The model has no rule for it
  // yet, so no rule answers that publish. QM07 adds the rule and deletes this
  // definition.
  pure def awaitsDeferBehindHeldVersion(s: State, pocket_key: str, record_key: str, rank: int): bool = and {
    valid_rank(rank),
    s.records.keys().contains((pocket_key, record_key)),
    rank > s.records.get((pocket_key, record_key)).rank,
    match s.records.get((pocket_key, record_key)).status {
      | RecordHeld(held) => held.deferred_position == NothingDeferred
      | RecordQueued => false
    },
  }

  // A step no rule answers changes nothing and hands back either one of the
  // five refusals in reach, or `NoAnswer` only on `StepInit` or a
  // `StepPublish` waiting for `DeferBehindHeldVersion` (never on `StepPull`
  // or `StepRelease`, and never a success answer). QM07 removes the deferral
  // case.
  val UnansweredStepChangesNothing =
    fired == Set() implies and {
      state == prev,
      match answer {
        | NoAnswer =>
            match last {
              | StepInit => true
              | StepPublish(taken) => awaitsDeferBehindHeldVersion(prev, taken.pocket, taken.key, taken.rank)
              | StepPull(taken) => false
              | StepRelease(taken) => false
            }
        | RankOutOfRange(r) => true
        | InvalidRecordName(r) => true
        | EqualRank(r) => true
        | LeaseNotActive(r) => true
        | LeaseNotYours(r) => true
        | _ => false
      },
    }

  // ActionsNameTheirLease, for a release: one that names a lease id never
  // issued, or not active, or not the consumer's, is answered by no rule. Read
  // from `prev`, through no `guard_` definition.
  val ActionsNameTheirLease_release =
    match last {
      | StepRelease(taken) => fired != Set() implies
          prev.leases.indices().exists(l => and {
            prev.leases[l].id == taken.lease,
            prev.leases[l].status == LeaseActive,
            prev.leases[l].consumer == taken.consumer,
          })
      | _ => true
    }

  // A pull by a consumer that holds a lease fires PullWithinLease, and none of
  // PullClaimsFrontPocket, PullFindsNoPocket or PullClaimsNothing: each of
  // those three requires `not exists Lease{consumer: consumer, status: active}`.
  // Read from `prev`, through no `guard_` definition.
  val LeaseHolderPullsWithinLease =
    match last {
      | StepPull(taken) =>
          prev.leases.indices().exists(l => prev.leases[l].consumer == taken.consumer and prev.leases[l].status == LeaseActive)
            implies and {
              fired.contains(PullWithinLease),
              not(fired.contains(PullClaimsFrontPocket) or fired.contains(PullFindsNoPocket) or fired.contains(PullClaimsNothing)),
            }
      | _ => true
    }

  // ---------------------------------------------------------------------------
  // Parts of the publish guarantees
  // ---------------------------------------------------------------------------

  // Four parts of guarantees whose owner states them whole later, each named
  // for what it says. The two that speak of a record speak only of one that is
  // queued before the step, so they stay true now that records are held. The
  // count carries one exception: it counts the four publish rules the model
  // has, and a higher rank onto a held record is answered by the fifth,
  // DeferBehindHeldVersion.

  // PublishRefusals, for RankOutOfRange: a publish whose rank is outside the
  // signed 64-bit range is answered by no rule and hands back RankOutOfRange
  // with the publish's pocket key, record key and rank (even when its record
  // name is also invalid: RankOutOfRange precedes InvalidRecordName), and
  // nothing else hands back RankOutOfRange. Read from `last`, `fired` and
  // `answer`, through no `guard_` definition and not through `publishRefusal`.
  val PublishRefusals_RankOutOfRange =
    match last {
      | StepPublish(taken) => {
          val outOfRange = taken.rank < -9223372036854775808 or taken.rank > 9223372036854775807
          match answer {
            | RankOutOfRange(r) => and {
                outOfRange,
                fired == Set(),
                r == { pocket_key: taken.pocket, record_key: taken.key, rank: taken.rank },
              }
            | _ => not(outOfRange)
          }
        }
      | _ =>
          match answer {
            | RankOutOfRange(r) => false
            | _ => true
          }
    }

  // Part of NeverRefusedForCapacity. In any state, a publish with a rank in
  // range and a valid record name is answered by exactly one publish rule,
  // unless the pocket has a record of that key at that rank, or
  // DeferBehindHeldVersion would answer it: then by none; a publish whose rank
  // is out of range or whose record name is invalid is answered by none. It
  // counts guards in the state, whatever step was taken, and reads no ghost.
  // No guard reads the payload, so the count is taken over `publishNames` and
  // `ranks`.
  val PublishAnsweredByOneRule =
    publishNames.forall(name => ranks.forall(rank => {
      val pocket_key = name._1
      val record_key = name._2
      val answering =
        (if (guard_PublishIntoNewPocket(state, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_PublishNewKey(state, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_Supersede(state, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_DropStalePublish(state, pocket_key, record_key, rank)) 1 else 0)
      val atStoredRank = and {
        state.records.keys().contains((pocket_key, record_key)),
        state.records.get((pocket_key, record_key)).rank == rank,
      }
      // Stated directly by the signed 64-bit decimal bounds and membership in
      // `validNames`, through no `valid_rank`, `minRank`, `maxRank` or
      // `valid_record_name`, so a mutant on `valid_rank` or
      // `valid_record_name` (such as refusing an endpoint or a valid name) is
      // caught here. The temporary `awaitsDeferBehindHeldVersion` exception
      // below still shares `valid_rank` (deleted when QM07 adds
      // DeferBehindHeldVersion); a mutant on `valid_rank` is still caught on a
      // publish of a valid name onto a key no lease holds (in state 0 already).
      val outOfRange = rank < -9223372036854775808 or rank > 9223372036854775807
      val badName = not(validNames.contains(name))
      answering == (if (outOfRange or badName or atStoredRank or awaitsDeferBehindHeldVersion(state, pocket_key, record_key, rank)) 0 else 1)
    }))

  // Part of OldestSlotNewestPayload. A record that is queued before a step and
  // queued after it has the same position in both.
  val QueuedRecordKeepsPosition =
    prev.records.keys().forall(r =>
      (and {
        prev.records.get(r).status == RecordQueued,
        state.records.keys().contains(r),
        state.records.get(r).status == RecordQueued,
      }) implies state.records.get(r).position == prev.records.get(r).position)

  // Part of EveryDropIsVisible. For a record that is queued before a step: if
  // its rank or its payload differs after it, the version it had before is
  // among the entries the step appended to the superseded queue, with reason
  // superseded; if the step is an in-range publish of its key below the rank
  // it had, the published version is among them with reason stale; and if that
  // in-range publish is above the rank it had, the version it had before is
  // among them with reason superseded. Because `r` is already in
  // `prev.records`, `(taken.pocket, taken.key) == r` already carries a valid
  // record name, so this property reads no `valid_record_name`.
  val ShedVersionIsQueued =
    prev.records.keys().forall(r => prev.records.get(r).status == RecordQueued implies {
      val before = prev.records.get(r)
      val appended = state.superseded.indices().filter(i => i >= prev.superseded.length())
      and {
        (and {
          state.records.keys().contains(r),
          or { state.records.get(r).rank != before.rank, state.records.get(r).payload != before.payload },
        }) implies appended.exists(i => state.superseded[i] == {
          pocket: r._1,
          key: r._2,
          rank: before.rank,
          payload: before.payload,
          reason: ReasonSuperseded,
        }),
        match last {
          | StepPublish(taken) =>
              (and {
                valid_rank(taken.rank),
                taken.pocket == r._1,
                taken.key == r._2,
                taken.rank < before.rank,
              }) implies appended.exists(i => state.superseded[i] == {
                pocket: taken.pocket,
                key: taken.key,
                rank: taken.rank,
                payload: { tag: taken.tag, pocket: taken.pocket, key: taken.key, rank: taken.rank },
                reason: ReasonStale,
              })
          | _ => true
        },
        match last {
          | StepPublish(taken) =>
              (and {
                valid_rank(taken.rank),
                taken.pocket == r._1,
                taken.key == r._2,
                taken.rank > before.rank,
              }) implies appended.exists(i => state.superseded[i] == {
                pocket: r._1,
                key: r._2,
                rank: before.rank,
                payload: before.payload,
                reason: ReasonSuperseded,
              })
          | _ => true
        },
      }
    })

  // ---------------------------------------------------------------------------
  // The consuming guarantees
  // ---------------------------------------------------------------------------

  // Six guarantees of the Consuming surface. The first has a part that counts
  // the pull guards in the state; LeaseIdsNeverReused is read from
  // `state.leases`, which keeps ended leases in granting order. The other four
  // are each read from the ghosts and from no definition the pull's or the
  // release's action reads; each is said of one step, and a later ticket adds
  // steps and never edits one of the four.

  // The first part of ConsumerIdAcceptedOnFirstUse, below: where the step is a
  // pull, exactly one of the four rules that answer the trigger is in `fired`;
  // HoldRecord may be there beside it. Read from the ghosts, through no
  // `guard_` definition. It speaks only of the ids that pulled.
  val pullFiredOneRule =
    match last {
      | StepPull(taken) =>
          ((if (fired.contains(PullWithinLease)) 1 else 0) +
            (if (fired.contains(PullClaimsFrontPocket)) 1 else 0) +
            (if (fired.contains(PullFindsNoPocket)) 1 else 0) +
            (if (fired.contains(PullClaimsNothing)) 1 else 0)) == 1
      | _ => true
    }

  // The second part: in any state, for every id in `consumerIds`, at a limit
  // below 1 (0) and at one at least 1 (1), exactly one of the four pull guards
  // holds. Every pull guard depends on `limit` only through `limit >= 1` or
  // `limit < 1`, so those two limits stand for every limit. It counts guards
  // in the state, whatever step was taken, and reads no ghost, as
  // PublishAnsweredByOneRule does.
  val everyIdAnsweredByOneRule =
    consumerIds.forall(consumer => Set(0, 1).forall(limit => {
      val answering =
        (if (guard_PullWithinLease(state, consumer, limit)) 1 else 0) +
        (if (guard_PullClaimsFrontPocket(state, consumer, limit)) 1 else 0) +
        (if (guard_PullFindsNoPocket(state, consumer, limit)) 1 else 0) +
        (if (guard_PullClaimsNothing(state, consumer, limit)) 1 else 0)
      answering == 1
    }))

  // ConsumerIdAcceptedOnFirstUse: "A consumer id is sent with every pull, ack,
  // nack, renew and release. Nothing registers one: a pull is accepted from
  // an id the first time it is sent. No rule asks whether an id was sent
  // before: an id that holds no active lease is shown no lease, and an ack,
  // nack, renew or release sent with it is judged by the lease it names, as
  // ActionsNameTheirLease says. One id holds at most one active lease
  // (OneActiveLeasePerConsumer). So two workers that send the same id share
  // one lease: a pull by either extends it and is handed its batch under it,
  // and either can ack, nack, renew or release under it. Nothing detects
  // that."
  // The property checks "a pull is accepted from an id the first time it is
  // sent": a pull is answered whoever sends it and whatever was sent before.
  // Both parts above, and the second is what makes it speak of every id and
  // not only of the ids that pulled. An `if`, not a conjunction, for the
  // reason HeldSetStableUntilLeaseEnds gives.
  // The other sentences are other properties', or nobody's yet. "One id
  // holds at most one active lease" is OneActiveLeasePerConsumer. The ack,
  // nack, renew and release "judged by the lease it names" are
  // ActionsNameTheirLease, whose owner has not landed; for a release,
  // ActionsNameTheirLease_release stands for it. "Shown no lease" is the
  // surface's `exposes`, which the model does not have: no step reads a
  // lease. That a pull by either worker "is handed its batch under it" is
  // LeaseHolderPullsWithinLease and effect_PullWithinLease, a consumer being
  // its id; that it "extends it" is `lease.expires_at`, which the model does
  // not write ("Not yet modelled").
  val ConsumerIdAcceptedOnFirstUse =
    if (pullFiredOneRule) everyIdAnsweredByOneRule else false

  // ExclusivePocket: "While a lease is active no other consumer id is handed a
  // record from its pocket." Where a step hands out a batch with a record: it
  // is addressed to the consumer id that pulled, no lease that was active on
  // its pocket carries another id, and its lease is active, on that pocket,
  // and carries that id.
  val ExclusivePocket =
    match answer {
      | Batch(batch) => batch.records.length() > 0 implies
          match last {
            | StepPull(taken) => and {
                batch.consumer == taken.consumer,
                prev.leases.indices().forall(l =>
                  (prev.leases[l].status == LeaseActive and prev.leases[l].pocket == batch.pocket)
                    implies prev.leases[l].consumer == taken.consumer),
                state.leases.indices().exists(l => and {
                  state.leases[l].id == batch.lease,
                  state.leases[l].status == LeaseActive,
                  state.leases[l].pocket == batch.pocket,
                  state.leases[l].consumer == taken.consumer,
                }),
              }
            | _ => false
          }
      | _ => true
    }

  // LeaseIdsNeverReused: "A lease's id is given to no other lease for the
  // deployment's life, whether the first lease is active, ended or forgotten.
  // Ids only rise: each lease's id is above the id of the lease granted
  // before it." `leases` keeps every lease granted so far, active and ended,
  // in granting order, so strictly rising ids along `leases` state both
  // sentences without a top-level conjunction.
  val LeaseIdsNeverReused =
    state.leases.indices().forall(a => state.leases.indices().forall(b =>
      a < b implies state.leases[a].id < state.leases[b].id))

  // OldestFirst: "A batch holds the queued records with the smallest
  // position, in that order, never more than max_pull_batch and never more
  // than limit when limit is positive. Inside a held lease a limit below 1
  // yields an empty batch and extends the lease; without an active lease a
  // limit below 1 claims no pocket and yields NothingClaimed, whether or not
  // a pocket is queued, not an error."
  val OldestFirst =
    match last {
      | StepPull(taken) =>
          if (taken.limit < 1 and prev.leases.indices().forall(l =>
            not(prev.leases[l].consumer == taken.consumer and prev.leases[l].status == LeaseActive)))
            and {
              answer == NothingClaimed({ consumer: taken.consumer }),
              state == prev,
            }
          else if (taken.limit < 1)
            match answer {
              | Batch(batch) => batch.records.length() == 0
              | _ => false
            }
          else
            match answer {
              | Batch(batch) => isOldestBatch(prev, batch.pocket, taken.limit, batch.records)
              | _ => true
            }
      | _ =>
          match answer {
            | Batch(batch) => false
            | _ => true
          }
    }

  // OneVisitPerKeyPerLease: "A key handed out under a lease is not handed out
  // again under that lease." Said of one step: no record of a batch was held
  // before it. A key handed out is held, and by HeldSetStableUntilLeaseEnds it
  // stays held while its lease is active, so no later batch under that lease
  // holds it (decision 0022).
  val OneVisitPerKeyPerLease =
    match answer {
      | Batch(batch) => batch.records.indices().forall(i => not(holds(prev, (batch.pocket, batch.records[i].key))))
      | _ => true
    }

  // "an ack or a nack under that lease sets a mark": the step is an ack or a
  // nack that names that lease, its pocket and that key, sent with the lease's
  // consumer id. `Step` has neither yet, so no step is one (QM06).
  def ownMark(lease: int, record_key: str): bool =
    false

  // "not dropped, not made a SupersededRecord and not made a DeadLetter": the
  // step appended, to a queue of shed versions, the held version of `r` as
  // the loser: an entry of the superseded queue for that pocket and key, at
  // the held rank and the held payload, with reason superseded. An entry with
  // reason stale is the version a publish offered, not the held one. There is
  // no dead-letter queue yet (QM06).
  def heldVersionShed(r: (str, str), held: Held): bool =
    state.superseded.indices().exists(i => and {
      i >= prev.superseded.length(),
      state.superseded[i].pocket == r._1,
      state.superseded[i].key == r._2,
      state.superseded[i].rank == held.held_rank,
      state.superseded[i].payload == held.held_payload,
      state.superseded[i].reason == ReasonSuperseded,
    })

  // HeldSetStableUntilLeaseEnds: "A record handed out under a lease stays in
  // it, at the rank and payload it was handed out with, until that lease
  // ends: a pull adds records, an ack or a nack under that lease sets a mark,
  // and nothing else changes it. While the lease is active the version handed
  // out is not dropped, not made a SupersededRecord and not made a
  // DeadLetter." For a lease active before a step and after it, each record
  // its pocket held is still held, at the same held rank and held payload,
  // with the same mark unless the step is an ack or a nack of it under that
  // lease, and its held version was not shed. For a lease active after a
  // step, each record its pocket holds that was not held before is in the
  // batch the step handed out, which names that lease, and the step is a pull
  // sent with the lease's consumer id.
  // The first part, for the lease `l`: what it held, it holds.
  def heldSetKept(l: int): bool =
    (and { l < prev.leases.length(), prev.leases[l].status == LeaseActive, state.leases[l].status == LeaseActive }) implies
      prev.records.keys().forall(r => r._1 == prev.leases[l].pocket implies
        match prev.records.get(r).status {
          | RecordHeld(before) => and {
              if (state.records.keys().contains(r))
                match state.records.get(r).status {
                  | RecordHeld(after) => and {
                      after.held_rank == before.held_rank,
                      after.held_payload == before.held_payload,
                      ownMark(prev.leases[l].id, r._2) or after.mark == before.mark,
                    }
                  | RecordQueued => false
                }
              else false,
              not(heldVersionShed(r, before)),
            }
          | RecordQueued => true
        })

  // The second part, for the lease `l`: what it newly holds, a pull sent with
  // its consumer id handed out.
  def heldSetGrowsByPull(l: int): bool =
    state.leases[l].status == LeaseActive implies
      state.records.keys().forall(r => (and { r._1 == state.leases[l].pocket, holds(state, r), not(holds(prev, r)) }) implies
        match answer {
          | Batch(batch) => and {
              batch.lease == state.leases[l].id,
              batch.records.indices().exists(i => batch.records[i].key == r._2),
              match last {
                | StepPull(taken) => taken.consumer == state.leases[l].consumer
                | _ => false
              },
            }
          | _ => false
        })

  // Both parts, of every lease. An `if`, not a conjunction: `just verify-quint`
  // counts one state invariant for each property, and Apalache counts each
  // conjunct of a conjunction, under a `forall` too.
  val HeldSetStableUntilLeaseEnds =
    state.leases.indices().forall(l => if (heldSetKept(l)) heldSetGrowsByPull(l) else false)

  // ---------------------------------------------------------------------------
  // Named refusals and record names (appended to keep earlier shard positions)
  // ---------------------------------------------------------------------------

  // PublishRefusals, for EqualRank: a publish whose rank is in the signed
  // 64-bit range and equals the stored rank of that pocket and key is answered
  // by no rule and hands back EqualRank with the publish's pocket key, record
  // key and rank, and nothing else hands back EqualRank (so a deferral step
  // awaiting QM07 cannot carry it). Because every stored record in
  // `prev.records` already has a valid record name (`RecordNameValid`), no
  // reachable state has both an invalid name and an equal stored rank, so the
  // model does not claim to prove InvalidRecordName before EqualRank. Read from
  // `prev`, `last`, `fired` and `answer`, through no `guard_` definition and
  // not through `publishRefusal`.
  val PublishRefusals_EqualRank =
    match last {
      | StepPublish(taken) => {
          val equalRank =
            if (prev.records.keys().contains((taken.pocket, taken.key))) and {
              -9223372036854775808 <= taken.rank,
              taken.rank <= 9223372036854775807,
              prev.records.get((taken.pocket, taken.key)).rank == taken.rank,
            } else false
          match answer {
            | EqualRank(r) => and {
                equalRank,
                fired == Set(),
                r == { pocket_key: taken.pocket, record_key: taken.key, rank: taken.rank },
              }
            | _ => not(equalRank)
          }
        }
      | _ =>
          match answer {
            | EqualRank(r) => false
            | _ => true
          }
    }

  // LeaseActionRefusals, for LeaseNotActive (release): a release naming an id
  // that no active lease in `prev.leases` has — whether never granted (not a
  // member of `prev.leases`) or ended (whether the caller's or another
  // consumer's) — is answered by no rule and hands back LeaseNotActive with
  // the caller's consumer id and the lease id, and nothing else hands back
  // LeaseNotActive. Read from `prev`, `last`, `fired` and `answer`, through no
  // `guard_` definition and not through `releaseRefusal`.
  val LeaseActionRefusals_LeaseNotActive =
    match last {
      | StepRelease(taken) => {
          val notActive = not(prev.leases.indices().exists(l =>
            prev.leases[l].id == taken.lease and prev.leases[l].status == LeaseActive))
          match answer {
            | LeaseNotActive(r) => and {
                notActive,
                fired == Set(),
                r == { consumer: taken.consumer, lease: taken.lease },
              }
            | _ => not(notActive)
          }
        }
      | _ =>
          match answer {
            | LeaseNotActive(r) => false
            | _ => true
          }
    }

  // LeaseActionRefusals, for LeaseNotYours (release): a release naming the id
  // of an active lease in `prev.leases` whose consumer is not the caller is
  // answered by no rule and hands back LeaseNotYours with the caller's
  // consumer id and the lease id, and nothing else hands back LeaseNotYours.
  // Read from `prev`, `last`, `fired` and `answer`, through no `guard_`
  // definition and not through `releaseRefusal`.
  val LeaseActionRefusals_LeaseNotYours =
    match last {
      | StepRelease(taken) => {
          val notYours = prev.leases.indices().exists(l => and {
            prev.leases[l].id == taken.lease,
            prev.leases[l].status == LeaseActive,
            prev.leases[l].consumer != taken.consumer,
          })
          match answer {
            | LeaseNotYours(r) => and {
                notYours,
                fired == Set(),
                r == { consumer: taken.consumer, lease: taken.lease },
              }
            | _ => not(notYours)
          }
        }
      | _ =>
          match answer {
            | LeaseNotYours(r) => false
            | _ => true
          }
    }

  // PublishRefusals, for InvalidRecordName: a publish whose rank is in the
  // signed 64-bit range and whose record name is invalid (not in `validNames`)
  // is answered by no rule and hands back InvalidRecordName with the publish's
  // pocket key and record key, and nothing else hands back InvalidRecordName.
  // When a publish has both an out-of-range rank and an invalid record name,
  // RankOutOfRange wins. Because every stored record has a valid record name
  // (`RecordNameValid`), no reachable state has both an invalid name and an
  // equal stored rank, so the model does not claim to prove InvalidRecordName
  // before EqualRank. Read from `last`, `fired`, `answer` and `validNames`
  // directly, through no `guard_` definition, not through `valid_rank` or
  // `valid_record_name`, and not through `publishRefusal`.
  val PublishRefusals_InvalidRecordName =
    match last {
      | StepPublish(taken) => {
          val invalidName =
            if (-9223372036854775808 <= taken.rank and taken.rank <= 9223372036854775807)
              not(validNames.contains((taken.pocket, taken.key)))
            else false
          match answer {
            | InvalidRecordName(r) => and {
                invalidName,
                fired == Set(),
                r == { pocket_key: taken.pocket, record_key: taken.key },
              }
            | _ => not(invalidName)
          }
        }
      | _ =>
          match answer {
            | InvalidRecordName(r) => false
            | _ => true
          }
    }

  // Pocket: valid_pocket_key(key)
  // Stated directly as `validNames.contains((p, "x"))`, through no
  // `valid_pocket_key` or `valid_record_name`, so a mutant on either (or one
  // that drops the assumption `(p, k) valid implies (p, "x") valid` from
  // `init`) cannot carry this property with it.
  val PocketKeyValid =
    state.pockets.keys().forall(p => validNames.contains((p, "x")))

  // Record: valid_record_name(pocket.key, key)
  // Stated directly as `validNames.contains(r)`, through no
  // `valid_record_name`, so a mutant on `valid_record_name` (or a publish
  // guard that skips or misapplies it) cannot carry this property with it.
  val RecordNameValid =
    state.records.keys().forall(r => validNames.contains(r))

  // SupersededRecord: valid_record_name(pocket.key, key)
  // DeadLetterRecordNameValid is not modelled yet: the model has no
  // dead-letter queue (see "Not yet modelled"). Stated directly as
  // `validNames.contains((pocket, key))`, through no `valid_record_name`.
  val SupersededRecordNameValid =
    state.superseded.indices().forall(i =>
      validNames.contains((state.superseded[i].pocket, state.superseded[i].key)))

  // ---------------------------------------------------------------------------
  // Witnesses
  // ---------------------------------------------------------------------------

  val witness_PublishIntoNewPocket = fired.contains(PublishIntoNewPocket)
  val witness_PublishNewKey = fired.contains(PublishNewKey)
  val witness_Supersede = fired.contains(Supersede)
  val witness_DropStalePublish = fired.contains(DropStalePublish)
  val witness_PullWithinLease = fired.contains(PullWithinLease)
  val witness_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket)
  val witness_HoldRecord = fired.contains(HoldRecord)
  val witness_PullFindsNoPocket = fired.contains(PullFindsNoPocket)
  val witness_PullClaimsNothing = fired.contains(PullClaimsNothing)
  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)
  val witness_RequeueUnsettledRecord = fired.contains(RequeueUnsettledRecord)

  // A release that names an ended lease of the consumer's own, while the same
  // consumer holds the same pocket again under a later, active lease (one
  // granted after the lease named), and that is refused as LeaseNotActive.
  // Not a property: a run shows it reached. It reads no guard.
  val staleReleaseRefused =
    match last {
      | StepRelease(taken) =>
          prev.leases.indices().exists(old => and {
            prev.leases[old].id == taken.lease,
            prev.leases[old].status != LeaseActive,
            prev.leases[old].consumer == taken.consumer,
            prev.leases.indices().exists(later => and {
              later > old,
              prev.leases[later].status == LeaseActive,
              prev.leases[later].consumer == taken.consumer,
              prev.leases[later].pocket == prev.leases[old].pocket,
            }),
            fired == Set(),
            answer == LeaseNotActive({ consumer: taken.consumer, lease: taken.lease }),
          })
      | _ => false
    }

  // False on purpose after any step: a pass on an instance is trusted only
  // once this was violated through it.
  val Canary = last == StepInit
}

// The walk's domains and configuration (crates/libpachinko/tests/queue/walk.rs),
// for the constants the model has so far: `pocketKeys` carries one
// multi-segment key ("a/b"), `"x"` is in `recordKeys` so `valid_pocket_key(p)`
// = `valid_record_name(p, "x")` stays inside `tuples(pocketKeys, recordKeys)`,
// `"a"` and `"x"` appear in both `pocketKeys` and `recordKeys` so swapped
// arguments show (an asymmetric pair like `("a", "x")` swapped to `("x", "a")`
// still lies in `publishNames`), and `ranks` carries four valid values (both
// signed 64-bit endpoints plus 0 and 1) and both out-of-range neighbours
// (-2^63 - 1 and 2^63). `init` ranges over all 125 lawful validity relations
// over these 3 x 3 keys. The keys are not the walk's: its invalid names are
// literal, such as the empty pocket key, and here a key is an opaque name that
// `validNames` makes valid or not (see the grammar's paragraph in the header).
// Where another domain here is narrower than the walk's, "Not yet modelled"
// says so.
module pachinko_walk {
  import pachinko(
    payloadTags = Set("v0", "v1"),
    consumerIds = Set("c0", "c1", "c2"),
    pocketKeys = Set("a", "a/b", "x"),
    recordKeys = Set("x", "a", "k"),
    ranks = Set(-9223372036854775809, -9223372036854775808, 0, 1, 9223372036854775807, 9223372036854775808),
    pullLimits = Set(-1, 0, 1, 2, 3),
    max_pull_batch = 2
  ).*
}
