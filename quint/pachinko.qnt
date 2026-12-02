// -*- mode: Bluespec; -*-
//
// A Quint model of the Pachinko queue.
//
// docs/specs/pachinko.allium decides what the queue does. This model is derived
// from it and from nothing else, and never leads it: decision 0022,
// docs/decisions/0022-quint-model-of-the-queue.md. Sections follow the Allium's
// order. A rule of the Allium is an action branch, a `guard_`, an `effect_` and
// a `witness_`; an invariant of the Allium is a property under its Allium name.
// A property is a `val` whose name starts with an upper-case letter, or
// `effect_<Rule>`; no definition uses the `invariant` qualifier, so a `verify`
// checks only the properties named on its command line.
//
// The start is an empty deployment: nobody has joined, and there is no pocket,
// no record, no lease and no superseded record. The joins and the publish rules
// build every later state.
//
// The four publish rules read no size: no guard below counts the pockets, the
// records or the superseded queue, so none refuses a publish for capacity. That
// is shown by reading the four guards, not by a property.
//
// Not yet modelled
//
// One line for each behaviour the Allium allows and the model lacks, with the
// ticket that adds it. That ticket deletes the line.
//
// - A pull with a positive limit, `oldest` and `max_pull_batch`: `pullLimits` holds no positive limit, so every batch is empty (QM05)
// - PullWithinLease: a pull by a consumer that holds a lease is a step no rule answers (QM05)
// - HoldRecord, the held set, the `Handed` chain of a pull, and the `Freed` chain of a release with RequeueUnsettledRecord, which answers it for an unsettled record (QM05)
// - Ack, nack and renew, a record's mark, the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
// - ReleaseIdlesEmptyPocket and ReviveIdlePocket: no release idles a pocket, and no pocket is idle (QM06)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveIdlePocket: no pocket is idle, so no publish revives one (QM06)
// - What `ending_records` holds: it is empty, so every release that a rule answers requeues its pocket (QM06 and QM07)
// - DeferBehindHeldVersion, and the held case of Supersede, a held record with a version already deferred: no record is held, so Supersede has its queued case only (QM07)
// - Deferral behind a held version, with SupersedeUnsettledHeldVersion, ConsumeAckedVersionQueueDeferred and DeadLetterNackedVersionQueueDeferred, which answer `Freed` where a newer version is deferred (QM07)
// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)
// - The `PocketTouched` of PublishNewKey and Supersede, answered by ReviveParkedPocket: no pocket is parked, so no publish revives one (QM08)
// - The clock, every timestamp, the TTLs and decay (QM09)
module pachinko {
  // ---------------------------------------------------------------------------
  // Domains
  // ---------------------------------------------------------------------------

  // An instance at the foot of this file sets these. Each constant enters with
  // the ticket that first reads it.
  const publisherIds: Set[str]
  const consumerIds: Set[str]
  const pocketKeys: Set[str]
  const recordKeys: Set[str]
  const ranks: Set[int]
  const pullLimits: Set[int]

  // The Queue's `next_position` at the start. The Allium declares the Queue in
  // a `given` block and states no first value; no property reads an absolute
  // position.
  const firstPosition: int

  // ---------------------------------------------------------------------------
  // Entities
  // ---------------------------------------------------------------------------

  // Pocket. Its key is its key in `pockets`.
  type PocketStatus = PocketQueued | PocketLeased | PocketIdle | PocketParked
  type Pocket = { status: PocketStatus, position: int }

  // Payload. The Allium's is opaque; the model's is the publish's own
  // arguments, as the walk builds it, so two publishes carry the same payload
  // only if they have the same arguments.
  type Payload = { publisher: str, pocket: str, key: str, rank: int }

  // Record. Its pocket and its key are its key in `records`.
  type RecordStatus = RecordQueued | RecordHeld
  type Record = { rank: int, payload: Payload, position: int, status: RecordStatus }

  // SupersededRecord. Its pocket is named by its key.
  type ShedReason = ReasonSuperseded | ReasonStale
  type SupersededRecord = { pocket: str, key: str, rank: int, payload: Payload, reason: ShedReason }

  // Lease. Its identity is its index in `leases`, the order of granting. An
  // ended lease stays in the list, so an action can name one.
  type LeaseStatus = LeaseActive | LeaseReleased | LeaseExpired
  type Lease = { pocket: str, consumer: str, status: LeaseStatus }

  // The queue's state. `next_position` is the Queue's; `publishers` and
  // `consumers` hold the ids of the publishers and the consumers that have
  // joined; `superseded` holds the superseded records in the order they were
  // shed.
  type State = {
    next_position: int,
    publishers: Set[str],
    consumers: Set[str],
    pockets: str -> Pocket,
    records: (str, str) -> Record,
    superseded: List[SupersededRecord],
    leases: List[Lease],
  }

  // One variant for each Allium rule the model has so far, spelt as the Allium
  // spells it.
  type Rule =
    | PublisherJoins
    | ConsumerJoins
    | PublishIntoNewPocket
    | PublishNewKey
    | Supersede
    | DropStalePublish
    | PullClaimsFrontPocket
    | PullFindsNoPocket
    | ReleaseRequeuesPocket

  // The step taken, with the arguments `step` chose.
  type Step =
    | StepInit
    | StepPublisherJoins({ publisher: str })
    | StepConsumerJoins({ consumer: str })
    | StepPublish({ publisher: str, pocket: str, key: str, rank: int })
    | StepPull({ consumer: str, limit: int })
    | StepRelease({ consumer: str, lease: int })

  // What a step handed back. A batch names its lease and its pocket, with its
  // records' keys in the order they were handed out.
  type Answer =
    | NoAnswer
    | Batch({ consumer: str, lease: int, pocket: str, records: List[str] })
    | NoPocketAvailable({ consumer: str })

  var state: State

  // The ghosts. No guard and no effect on the state reads one.
  // `fired`: the rules the last step fired. `last`: the step taken. `answer`:
  // what it handed back. `prev`: the state before it.
  var fired: Set[Rule]
  var last: Step
  var answer: Answer
  var prev: State

  // exists Publisher{id: publisher}: the publisher has joined. A trigger that
  // takes a Publisher names one that exists, and only a join creates one.
  pure def publisherHasJoined(s: State, publisher: str): bool =
    s.publishers.contains(publisher)

  // exists Consumer{id: consumer}: the consumer has joined.
  pure def consumerHasJoined(s: State, consumer: str): bool =
    s.consumers.contains(consumer)

  // Consumer.active_leases: leases where status = active, by index.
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
  pure def frontPocket(s: State): str = {
    val free = queued_pockets(s)
    free.fold("", (front, p) => if (free.forall(q => s.pockets.get(p).position <= s.pockets.get(q).position)) p else front)
  }

  // The state with `pocket` at the back: at `next_position`, and the counter
  // advanced. For a pocket the state holds.
  pure def atBack(s: State, pocket: str): State = {
    ...s,
    pockets: s.pockets.setBy(pocket, p => { ...p, position: s.next_position }),
    next_position: s.next_position + 1,
  }

  // The state with a new pocket, queued, at the back: at `next_position`, and
  // the counter advanced. For a pocket key the state has no pocket of.
  pure def newAtBack(s: State, pocket: str): State = {
    ...s,
    pockets: s.pockets.put(pocket, { status: PocketQueued, position: s.next_position }),
    next_position: s.next_position + 1,
  }

  // ---------------------------------------------------------------------------
  // Start
  // ---------------------------------------------------------------------------

  // An empty deployment: nobody has joined, and nothing has been published.
  pure val emptyDeployment: State = {
    next_position: firstPosition,
    publishers: Set(),
    consumers: Set(),
    pockets: Map(),
    records: Map(),
    superseded: List(),
    leases: List(),
  }

  action init = all {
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
  // Identity
  // ---------------------------------------------------------------------------

  pure def guard_PublisherJoins(s: State, publisher_id: str): bool =
    // requires: not exists Publisher{id: publisher_id}
    not(publisherHasJoined(s, publisher_id))

  pure def guard_ConsumerJoins(s: State, consumer_id: str): bool =
    // requires: not exists Consumer{id: consumer_id}
    not(consumerHasJoined(s, consumer_id))

  action publisherJoins(publisher: str): bool =
    if (guard_PublisherJoins(state, publisher)) all {
      state' = { ...state, publishers: state.publishers.union(Set(publisher)) },
      fired' = Set(PublisherJoins),
      answer' = NoAnswer,
    } else unanswered

  action consumerJoins(consumer: str): bool =
    if (guard_ConsumerJoins(state, consumer)) all {
      state' = { ...state, consumers: state.consumers.union(Set(consumer)) },
      fired' = Set(ConsumerJoins),
      answer' = NoAnswer,
    } else unanswered

  // ---------------------------------------------------------------------------
  // Publish
  // ---------------------------------------------------------------------------

  // Four of the five rules that share the trigger, with disjoint guards. No
  // rule covers rank = stored rank, so that publish "is rejected and changes
  // nothing, whatever its payload". Each guard's first conjunct is the
  // trigger's `publisher`, a Publisher that exists.

  pure def guard_PublishIntoNewPocket(s: State, publisher: str, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(publisher, pocket_key, record_key, rank, payload)
    publisherHasJoined(s, publisher),
    // requires: not exists Pocket{key: pocket_key}
    not(s.pockets.keys().contains(pocket_key)),
  }

  pure def guard_PublishNewKey(s: State, publisher: str, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(publisher, pocket_key, record_key, rank, payload)
    publisherHasJoined(s, publisher),
    // let pocket = Pocket{key: pocket_key}
    // requires: exists pocket
    s.pockets.keys().contains(pocket_key),
    // requires: not exists Record{pocket: pocket, key: record_key}
    not(s.records.keys().contains((pocket_key, record_key))),
  }

  pure def guard_Supersede(s: State, publisher: str, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(publisher, pocket_key, record_key, rank, payload)
    publisherHasJoined(s, publisher),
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

  pure def guard_DropStalePublish(s: State, publisher: str, pocket_key: str, record_key: str, rank: int): bool = and {
    // when: Publish(publisher, pocket_key, record_key, rank, payload)
    publisherHasJoined(s, publisher),
    // let pocket = Pocket{key: pocket_key}
    // requires: exists pocket
    s.pockets.keys().contains(pocket_key),
    // let record = Record{pocket: pocket, key: record_key}
    // requires: exists record
    s.records.keys().contains((pocket_key, record_key)),
    // requires: rank < record.rank
    rank < s.records.get((pocket_key, record_key)).rank,
  }

  // The payload of a publish: its own arguments.
  pure def payloadOf(publisher: str, pocket: str, key: str, rank: int): Payload =
    { publisher: publisher, pocket: pocket, key: key, rank: rank }

  action publish(publisher: str, pocket: str, key: str, rank: int): bool =
    if (guard_PublishIntoNewPocket(state, publisher, pocket, key, rank)) {
      val entered = newAtBack(state, pocket)
      all {
        state' = {
          ...entered,
          records: entered.records.put((pocket, key), {
            rank: rank,
            payload: payloadOf(publisher, pocket, key, rank),
            position: entered.next_position,
            status: RecordQueued,
          }),
          next_position: entered.next_position + 1,
        },
        fired' = Set(PublishIntoNewPocket),
        answer' = NoAnswer,
      }
    } else if (guard_PublishNewKey(state, publisher, pocket, key, rank)) all {
      state' = {
        ...state,
        records: state.records.put((pocket, key), {
          rank: rank,
          payload: payloadOf(publisher, pocket, key, rank),
          position: state.next_position,
          status: RecordQueued,
        }),
        next_position: state.next_position + 1,
      },
      fired' = Set(PublishNewKey),
      answer' = NoAnswer,
    } else if (guard_Supersede(state, publisher, pocket, key, rank)) {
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
            payload: payloadOf(publisher, pocket, key, rank),
          }),
        },
        fired' = Set(Supersede),
        answer' = NoAnswer,
      }
    } else if (guard_DropStalePublish(state, publisher, pocket, key, rank)) {
      val stale = {
        pocket: pocket,
        key: key,
        rank: rank,
        payload: payloadOf(publisher, pocket, key, rank),
        reason: ReasonStale,
      }
      all {
        state' = { ...state, superseded: state.superseded.append(stale) },
        fired' = Set(DropStalePublish),
        answer' = NoAnswer,
      }
    } else unanswered

  // ---------------------------------------------------------------------------
  // Pull
  // ---------------------------------------------------------------------------

  pure def guard_PullClaimsFrontPocket(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(consumer, limit)
    consumerHasJoined(s, consumer),
    // requires: not exists Lease{consumer: consumer, status: active}
    consumer_active_leases(s, consumer).size() == 0,
    // let free = Pockets where status = queued
    // requires: free.count > 0
    queued_pockets(s).size() > 0,
    // let pocket = min_by(free, p => p.position)
    // requires: pocket.status = queued
    s.pockets.get(frontPocket(s)).status == PocketQueued,
  }

  pure def guard_PullFindsNoPocket(s: State, consumer: str, limit: int): bool = and {
    // when: Pull(consumer, limit)
    consumerHasJoined(s, consumer),
    // requires: not exists Lease{consumer: consumer, status: active}
    consumer_active_leases(s, consumer).size() == 0,
    // let free = Pockets where status = queued
    // requires: free.count = 0
    queued_pockets(s).size() == 0,
  }

  // oldest(pocket.queued_records, r => r.position, min(limit, config.max_pull_batch)):
  // none when n is not positive, and no pull limit is positive yet.
  pure def batch(s: State, pocket: str, limit: int): List[str] =
    List()

  action pull(consumer: str, limit: int): bool =
    if (guard_PullClaimsFrontPocket(state, consumer, limit)) {
      val pocket = frontPocket(state)
      all {
        state' = {
          ...state,
          leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
        },
        fired' = Set(PullClaimsFrontPocket),
        answer' = Batch({
          consumer: consumer,
          lease: state.leases.length(),
          pocket: pocket,
          records: batch(state, pocket, limit),
        }),
      }
    } else if (guard_PullFindsNoPocket(state, consumer, limit)) all {
      state' = state,
      fired' = Set(PullFindsNoPocket),
      answer' = NoPocketAvailable({ consumer: consumer }),
    } else unanswered

  // ---------------------------------------------------------------------------
  // Renew and release
  // ---------------------------------------------------------------------------

  pure def guard_ReleaseRequeuesPocket(s: State, consumer: str, lease: int): bool = and {
    // when: Release(consumer, lease). The lease is one the state holds: an
    // index past the list's end names a lease never issued.
    0 <= lease,
    lease < s.leases.length(),
    // requires: lease.status = active
    s.leases[lease].status == LeaseActive,
    // requires: lease.consumer = consumer
    s.leases[lease].consumer == consumer,
    // let pocket = lease.pocket
    // requires: pocket.status = leased
    s.pockets.get(s.leases[lease].pocket).status == PocketLeased,
    // requires: pocket.records.count > pocket.ending_records.count
    pocket_records(s, s.leases[lease].pocket).size() > ending_records(s, s.leases[lease].pocket).size(),
  }

  action release(consumer: str, lease: int): bool =
    if (guard_ReleaseRequeuesPocket(state, consumer, lease)) {
      val pocket = state.leases[lease].pocket
      val ended = {
        ...state,
        leases: state.leases.replaceAt(lease, { ...state.leases[lease], status: LeaseReleased }),
        pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketQueued }),
      }
      all {
        state' = atBack(ended, pocket),
        fired' = Set(ReleaseRequeuesPocket),
        answer' = NoAnswer,
      }
    } else unanswered

  // ---------------------------------------------------------------------------
  // Steps
  // ---------------------------------------------------------------------------

  // Every action over the whole of its domains, whatever the state holds, in an
  // instance that leaves no domain empty: every argument is chosen before any
  // action, so an empty set leaves no step at all. The lease is chosen from the
  // list's indices and the one index past its end, which stands for every lease
  // never issued. `step` writes `last` from the arguments it chose, and `prev`;
  // no action writes either.
  action step = {
    nondet publisher = publisherIds.oneOf()
    nondet consumer = consumerIds.oneOf()
    nondet pocket = pocketKeys.oneOf()
    nondet key = recordKeys.oneOf()
    nondet rank = ranks.oneOf()
    nondet limit = pullLimits.oneOf()
    nondet lease = state.leases.indices().union(Set(state.leases.length())).oneOf()
    any {
      all { publisherJoins(publisher), last' = StepPublisherJoins({ publisher: publisher }), prev' = state },
      all { consumerJoins(consumer), last' = StepConsumerJoins({ consumer: consumer }), prev' = state },
      all { publish(publisher, pocket, key, rank), last' = StepPublish({ publisher: publisher, pocket: pocket, key: key, rank: rank }), prev' = state },
      all { pull(consumer, limit), last' = StepPull({ consumer: consumer, limit: limit }), prev' = state },
      all { release(consumer, lease), last' = StepRelease({ consumer: consumer, lease: lease }), prev' = state },
    }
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

  // for a in Publishers: for b in Publishers: a != b implies a.id != b.id
  // True by representation: a publisher is its id (decision 0022).
  val UniquePublisherId =
    state.publishers.forall(a => state.publishers.forall(b => a != b implies a != b))

  // for a in Consumers: for b in Consumers: a != b implies a.id != b.id
  // True by representation: a consumer is its id (decision 0022).
  val UniqueConsumerId =
    state.consumers.forall(a => state.consumers.forall(b => a != b implies a != b))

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

  // for c in Consumers: c.active_leases.count <= 1
  val OneActiveLeasePerConsumer =
    state.consumers.forall(c => consumer_active_leases(state, c).size() <= 1)

  // for a in Pockets: for b in Pockets: a != b implies a.position != b.position
  val UniquePocketPosition =
    state.pockets.keys().forall(a => state.pockets.keys().forall(b =>
      a != b implies state.pockets.get(a).position != state.pockets.get(b).position))

  // for a in Records: for b in Records: a != b implies a.position != b.position
  val UniqueRecordPosition =
    state.records.keys().forall(a => state.records.keys().forall(b =>
      a != b implies state.records.get(a).position != state.records.get(b).position))

  // for p in Pockets: p.position < queue.next_position
  val PocketPositionsBelowNext =
    state.pockets.keys().forall(p => state.pockets.get(p).position < state.next_position)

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

  val effect_PublisherJoins = fired.contains(PublisherJoins) implies
    match last {
      | StepPublisherJoins(taken) => and {
          // ensures: Publisher.created(id: publisher_id)
          not(prev.publishers.contains(taken.publisher)),
          state.publishers == prev.publishers.union(Set(taken.publisher)),
          // Frame.
          state.next_position == prev.next_position,
          state.consumers == prev.consumers,
          state.pockets == prev.pockets,
          state.records == prev.records,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          answer == NoAnswer,
        }
      | _ => false
    }

  val effect_ConsumerJoins = fired.contains(ConsumerJoins) implies
    match last {
      | StepConsumerJoins(taken) => and {
          // ensures: Consumer.created(id: consumer_id)
          not(prev.consumers.contains(taken.consumer)),
          state.consumers == prev.consumers.union(Set(taken.consumer)),
          // Frame.
          state.next_position == prev.next_position,
          state.publishers == prev.publishers,
          state.pockets == prev.pockets,
          state.records == prev.records,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          answer == NoAnswer,
        }
      | _ => false
    }

  val effect_PublishIntoNewPocket = fired.contains(PublishIntoNewPocket) implies
    match last {
      | StepPublish(taken) => and {
          // let pocket_position = queue.next_position
          // ensures: Pocket.created(key: pocket_key, status: queued, position: pocket_position)
          // `consecutive_expiries: 0` is not written yet: the field is not modelled.
          not(prev.pockets.keys().contains(taken.pocket)),
          state.pockets == prev.pockets.put(taken.pocket, { status: PocketQueued, position: prev.next_position }),
          // let record_position = queue.next_position + 1
          // ensures: Record.created(pocket: Pocket{key: pocket_key}, key: record_key, rank: rank,
          //   payload: payload, position: record_position, status: queued)
          not(prev.records.keys().contains((taken.pocket, taken.key))),
          state.records == prev.records.put((taken.pocket, taken.key), {
            rank: taken.rank,
            payload: { publisher: taken.publisher, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.next_position + 1,
            status: RecordQueued,
          }),
          // ensures: queue.next_position = record_position + 1
          state.next_position == prev.next_position + 1 + 1,
          // Frame.
          state.publishers == prev.publishers,
          state.consumers == prev.consumers,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          answer == NoAnswer,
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
            payload: { publisher: taken.publisher, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.next_position,
            status: RecordQueued,
          }),
          // ensures: queue.next_position = position + 1
          state.next_position == prev.next_position + 1,
          // ensures: PocketTouched(pocket_key: pocket_key)
          // No rule answers it yet: no pocket is idle or parked.
          // Frame.
          state.publishers == prev.publishers,
          state.consumers == prev.consumers,
          state.pockets == prev.pockets,
          state.superseded == prev.superseded,
          state.leases == prev.leases,
          answer == NoAnswer,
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
          // `shed_at` and `expires_at` are not written yet: the model has no clock.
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
            payload: { publisher: taken.publisher, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            position: prev.records.get((taken.pocket, taken.key)).position,
            status: prev.records.get((taken.pocket, taken.key)).status,
          }),
          // ensures: PocketTouched(pocket_key: pocket_key)
          // No rule answers it yet: no pocket is idle or parked.
          // Frame.
          state.next_position == prev.next_position,
          state.publishers == prev.publishers,
          state.consumers == prev.consumers,
          state.pockets == prev.pockets,
          state.leases == prev.leases,
          answer == NoAnswer,
        }
      | _ => false
    }

  val effect_DropStalePublish = fired.contains(DropStalePublish) implies
    match last {
      | StepPublish(taken) => and {
          // ensures: SupersededRecord.created(pocket: pocket, key: record_key, rank: rank,
          //   payload: payload, reason: stale)
          // `shed_at` and `expires_at` are not written yet: the model has no clock.
          state.superseded == prev.superseded.append({
            pocket: taken.pocket,
            key: taken.key,
            rank: taken.rank,
            payload: { publisher: taken.publisher, pocket: taken.pocket, key: taken.key, rank: taken.rank },
            reason: ReasonStale,
          }),
          // "A stale publish changes no record and does not touch the pocket".
          state.records == prev.records,
          state.pockets == prev.pockets,
          state.next_position == prev.next_position,
          // Frame.
          state.publishers == prev.publishers,
          state.consumers == prev.consumers,
          state.leases == prev.leases,
          answer == NoAnswer,
        }
      | _ => false
    }

  val effect_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket) implies
    match last {
      | StepPull(taken) => {
          // let free = Pockets where status = queued
          val free = prev.pockets.keys().filter(p => prev.pockets.get(p).status == PocketQueued)
          free.exists(pocket => and {
            // let pocket = min_by(free, p => p.position)
            free.forall(other => prev.pockets.get(pocket).position <= prev.pockets.get(other).position),
            // ensures: Lease.created(pocket: pocket, consumer: consumer, status: active)
            state.leases == prev.leases.append({ pocket: pocket, consumer: taken.consumer, status: LeaseActive }),
            // ensures: pocket.status = leased
            state.pockets == prev.pockets.set(pocket, { ...prev.pockets.get(pocket), status: PocketLeased }),
            // ensures: Batch(consumer, lease: Lease{pocket, consumer, status: active}, pocket, records: batch)
            // The lease is looked up in the resulting state. The batch is none:
            // no pull limit is positive yet.
            state.leases.indices().exists(granted => and {
              state.leases[granted] == { pocket: pocket, consumer: taken.consumer, status: LeaseActive },
              answer == Batch({ consumer: taken.consumer, lease: granted, pocket: pocket, records: List() }),
            }),
            // Frame.
            state.next_position == prev.next_position,
            state.publishers == prev.publishers,
            state.consumers == prev.consumers,
            state.records == prev.records,
            state.superseded == prev.superseded,
          })
        }
      | _ => false
    }

  val effect_PullFindsNoPocket = fired.contains(PullFindsNoPocket) implies
    match last {
      | StepPull(taken) => and {
          // ensures: NoPocketAvailable(consumer: consumer)
          answer == NoPocketAvailable({ consumer: taken.consumer }),
          // Frame: the rule writes nothing.
          state == prev,
        }
      | _ => false
    }

  val effect_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket) implies
    match last {
      | StepRelease(taken) => and {
          // The lease is one `prev` holds.
          0 <= taken.lease,
          taken.lease < prev.leases.length(),
          // ensures: lease.status = released
          state.leases == prev.leases.replaceAt(taken.lease, { ...prev.leases[taken.lease], status: LeaseReleased }),
          // let pocket = lease.pocket
          // let position = queue.next_position
          // ensures: pocket.status = queued
          // ensures: pocket.position = position
          state.pockets == prev.pockets.set(prev.leases[taken.lease].pocket, { status: PocketQueued, position: prev.next_position }),
          // ensures: queue.next_position = position + 1
          state.next_position == prev.next_position + 1,
          // Frame.
          state.publishers == prev.publishers,
          state.consumers == prev.consumers,
          state.records == prev.records,
          state.superseded == prev.superseded,
          answer == NoAnswer,
        }
      | _ => false
    }

  // ---------------------------------------------------------------------------
  // The labels
  // ---------------------------------------------------------------------------

  // Whether `rule` answers the step `taken` in the state `s`.
  pure def answers(rule: Rule, s: State, taken: Step): bool =
    match taken {
      | StepInit => false
      | StepPublisherJoins(j) =>
          rule == PublisherJoins and guard_PublisherJoins(s, j.publisher)
      | StepConsumerJoins(j) =>
          rule == ConsumerJoins and guard_ConsumerJoins(s, j.consumer)
      | StepPublish(p) => or {
          rule == PublishIntoNewPocket and guard_PublishIntoNewPocket(s, p.publisher, p.pocket, p.key, p.rank),
          rule == PublishNewKey and guard_PublishNewKey(s, p.publisher, p.pocket, p.key, p.rank),
          rule == Supersede and guard_Supersede(s, p.publisher, p.pocket, p.key, p.rank),
          rule == DropStalePublish and guard_DropStalePublish(s, p.publisher, p.pocket, p.key, p.rank),
        }
      | StepPull(p) => or {
          rule == PullClaimsFrontPocket and guard_PullClaimsFrontPocket(s, p.consumer, p.limit),
          rule == PullFindsNoPocket and guard_PullFindsNoPocket(s, p.consumer, p.limit),
        }
      | StepRelease(r) =>
          rule == ReleaseRequeuesPocket and guard_ReleaseRequeuesPocket(s, r.consumer, r.lease)
    }

  // Every rule the model has. A change that adds a variant to `Rule` adds it
  // here: `FiredMatchesGuards` fails if `fired` holds a rule this set lacks.
  pure val rules: Set[Rule] = Set(
    PublisherJoins, ConsumerJoins,
    PublishIntoNewPocket, PublishNewKey, Supersede, DropStalePublish,
    PullClaimsFrontPocket, PullFindsNoPocket, ReleaseRequeuesPocket
  )

  // `fired` holds exactly the rules whose guard held, in `prev`, for the step
  // `last` names.
  val FiredMatchesGuards =
    if (fired.subseteq(rules)) rules.forall(rule => fired.contains(rule) iff answers(rule, prev, last)) else false

  // A step no rule answers changes nothing and hands nothing back.
  val UnansweredStepChangesNothing =
    fired == Set() implies and { state == prev, answer == NoAnswer }

  // ActionsNameTheirLease, for a release: one that names a lease never issued,
  // or not active, or not the consumer's, is answered by no rule. Read from
  // `prev`, through no `guard_` definition.
  val ActionsNameTheirLease_release =
    match last {
      | StepRelease(taken) => fired != Set() implies and {
          0 <= taken.lease,
          taken.lease < prev.leases.length(),
          prev.leases[taken.lease].status == LeaseActive,
          prev.leases[taken.lease].consumer == taken.consumer,
        }
      | _ => true
    }

  // A publish, a pull or a release that a rule answers is by a party that had
  // joined. Read from `prev`, through no `guard_` definition.
  val AnsweredStepIsByJoinedParty =
    match last {
      | StepPublish(taken) => fired != Set() implies prev.publishers.contains(taken.publisher)
      | StepPull(taken) => fired != Set() implies prev.consumers.contains(taken.consumer)
      | StepRelease(taken) => fired != Set() implies prev.consumers.contains(taken.consumer)
      | _ => true
    }

  // ---------------------------------------------------------------------------
  // Parts of the publish guarantees
  // ---------------------------------------------------------------------------

  // Three parts of guarantees whose owner states them whole later, each named
  // for what it says. The two that speak of a record speak only of one that is
  // queued before the step, so they stay true once records are held. The count
  // does not: it counts the four publish rules the model has, and a higher
  // rank onto a held record is answered by the fifth, DeferBehindHeldVersion.

  // Part of NeverRefusedForCapacity. In any state, a publish by a publisher
  // that has joined is answered by exactly one publish rule, unless the pocket
  // has a record of that key at that rank: then by none. It counts guards in
  // the state, whatever step was taken, and reads no ghost.
  val PublishAnsweredByOneRule =
    state.publishers.forall(publisher => pocketKeys.forall(pocket_key => recordKeys.forall(record_key => ranks.forall(rank => {
      val answering =
        (if (guard_PublishIntoNewPocket(state, publisher, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_PublishNewKey(state, publisher, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_Supersede(state, publisher, pocket_key, record_key, rank)) 1 else 0) +
        (if (guard_DropStalePublish(state, publisher, pocket_key, record_key, rank)) 1 else 0)
      val atStoredRank = and {
        state.records.keys().contains((pocket_key, record_key)),
        state.records.get((pocket_key, record_key)).rank == rank,
      }
      answering == (if (atStoredRank) 0 else 1)
    }))))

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
  // superseded; if the step is a publish of its key, by a publisher that has
  // joined, below the rank it had, the published version is among them with
  // reason stale; and if that publish is above the rank it had, the version it
  // had before is among them with reason superseded.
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
                prev.publishers.contains(taken.publisher),
                taken.pocket == r._1,
                taken.key == r._2,
                taken.rank < before.rank,
              }) implies appended.exists(i => state.superseded[i] == {
                pocket: taken.pocket,
                key: taken.key,
                rank: taken.rank,
                payload: { publisher: taken.publisher, pocket: taken.pocket, key: taken.key, rank: taken.rank },
                reason: ReasonStale,
              })
          | _ => true
        },
        match last {
          | StepPublish(taken) =>
              (and {
                prev.publishers.contains(taken.publisher),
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
  // Witnesses
  // ---------------------------------------------------------------------------

  val witness_PublisherJoins = fired.contains(PublisherJoins)
  val witness_ConsumerJoins = fired.contains(ConsumerJoins)
  val witness_PublishIntoNewPocket = fired.contains(PublishIntoNewPocket)
  val witness_PublishNewKey = fired.contains(PublishNewKey)
  val witness_Supersede = fired.contains(Supersede)
  val witness_DropStalePublish = fired.contains(DropStalePublish)
  val witness_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket)
  val witness_PullFindsNoPocket = fired.contains(PullFindsNoPocket)
  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)

  // A release that names an ended lease of the consumer's own, while the same
  // consumer holds the same pocket again under a later, active lease (one
  // granted after the lease named), and that no rule answered. Not a property:
  // a run shows it reached. It reads no guard.
  val staleReleaseRefused =
    match last {
      | StepRelease(taken) => and {
          0 <= taken.lease,
          taken.lease < prev.leases.length(),
          prev.leases[taken.lease].status != LeaseActive,
          prev.leases[taken.lease].consumer == taken.consumer,
          prev.leases.indices().exists(later => and {
            later > taken.lease,
            prev.leases[later].status == LeaseActive,
            prev.leases[later].consumer == taken.consumer,
            prev.leases[later].pocket == prev.leases[taken.lease].pocket,
          }),
          fired == Set(),
        }
      | _ => false
    }

  // False on purpose after any step: a pass on an instance is trusted only
  // once this was violated through it.
  val Canary = last == StepInit
}

// The walk's domains and configuration (crates/libpachinko/tests/queue/walk.rs),
// for the constants the model has so far. Where a domain here is narrower than
// the walk's, "Not yet modelled" says so.
module pachinko_walk {
  import pachinko(
    publisherIds = Set("p0", "p1"),
    consumerIds = Set("c0", "c1", "c2"),
    pocketKeys = Set("a", "b", "c"),
    recordKeys = Set("k0", "k1", "k2"),
    ranks = Set(0, 1, 2, 3),
    pullLimits = Set(-1, 0),
    firstPosition = 0
  ).*
}
