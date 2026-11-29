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
// Not yet modelled
//
// One line for each behaviour the Allium allows and the model lacks, with the
// ticket that adds it. That ticket deletes the line.
//
// - PublisherJoins and ConsumerJoins: the start is a seed with every consumer joined (QM04)
// - Publish, records with a rank, a payload and a position, and the superseded queue: the seed holds two queued pockets with one queued record each (QM04)
// - A pull with a positive limit, `oldest` and `max_pull_batch`: `pullLimits` holds no positive limit, so every batch is empty (QM05)
// - PullWithinLease: a pull by a consumer that holds a lease is a step no rule answers (QM05)
// - HoldRecord, the held set, the `Handed` chain of a pull, and the `Freed` chain of a release with RequeueUnsettledRecord, which answers it for an unsettled record (QM05)
// - Ack, nack and renew, a record's mark, the dead-letter queue, and ConsumeAckedRecord and DeadLetterNackedRecord, which answer `Freed` for an acked and a nacked record (QM06)
// - ReleaseIdlesEmptyPocket and ReviveIdlePocket: no release idles a pocket, and no pocket is idle (QM06)
// - What `ending_records` holds: it is empty, so every release that a rule answers requeues its pocket (QM06 and QM07)
// - Deferral behind a held version, with SupersedeUnsettledHeldVersion, ConsumeAckedVersionQueueDeferred and DeadLetterNackedVersionQueueDeferred, which answer `Freed` where a newer version is deferred (QM07)
// - The lapse, parking and its revival, and `consecutive_expiries`: no lease expires, and no pocket is parked (QM08)
// - The clock, every timestamp, the TTLs and decay (QM09)
module pachinko {
  // ---------------------------------------------------------------------------
  // Domains
  // ---------------------------------------------------------------------------

  // An instance at the foot of this file sets these. Each constant enters with
  // the ticket that first reads it.
  const consumerIds: Set[str]
  const pullLimits: Set[int]

  // ---------------------------------------------------------------------------
  // Entities
  // ---------------------------------------------------------------------------

  // Pocket. Its key is its key in `pockets`.
  type PocketStatus = PocketQueued | PocketLeased | PocketIdle | PocketParked
  type Pocket = { status: PocketStatus, position: int }

  // Record. Its pocket and its key are its key in `records`.
  type RecordStatus = RecordQueued | RecordHeld
  type Record = { status: RecordStatus }

  // Lease. Its identity is its index in `leases`, the order of granting. An
  // ended lease stays in the list, so an action can name one.
  type LeaseStatus = LeaseActive | LeaseReleased | LeaseExpired
  type Lease = { pocket: str, consumer: str, status: LeaseStatus }

  // The queue's state. `next_position` is the Queue's; `consumers` holds the ids
  // of the consumers that have joined.
  type State = {
    next_position: int,
    consumers: Set[str],
    pockets: str -> Pocket,
    records: (str, str) -> Record,
    leases: List[Lease],
  }

  // One variant for each Allium rule the model has so far, spelt as the Allium
  // spells it.
  type Rule = PullClaimsFrontPocket | PullFindsNoPocket | ReleaseRequeuesPocket

  // The step taken, with the arguments `step` chose.
  type Step =
    | Init
    | Pull({ consumer: str, limit: int })
    | Release({ consumer: str, lease: int })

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

  // Consumer.active_leases: leases where status = active, by index.
  pure def consumer_active_leases(s: State, consumer: str): Set[int] =
    s.leases.indices().filter(i => s.leases[i].consumer == consumer and s.leases[i].status == LeaseActive)

  // Pocket.active_leases: leases where status = active, by index.
  pure def pocket_active_leases(s: State, pocket: str): Set[int] =
    s.leases.indices().filter(i => s.leases[i].pocket == pocket and s.leases[i].status == LeaseActive)

  // Pocket.records: Record with pocket = this.
  pure def pocket_records(s: State, pocket: str): Set[(str, str)] =
    s.records.keys().filter(r => r._1 == pocket)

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

  // The two definitions through which a guard or an action reads or writes the
  // pocket order. No action names a pocket's `position` outside this section.
  // The seed gives each pocket one, and the two position invariants and the
  // effects of the claim and the release name it themselves, from the Allium.

  // min_by(free, p => p.position): the queued pocket with the smallest
  // position. It yields "" where no pocket is queued, and is read only behind
  // `queued_pockets(s).size() > 0`. A fold, not `chooseSome`: the pinned Rust
  // evaluator, which names a violated property, does not support `chooseSome`.
  pure def frontPocket(s: State): str = {
    val free = queued_pockets(s)
    free.fold("", (front, p) => if (free.forall(q => s.pockets.get(p).position <= s.pockets.get(q).position)) p else front)
  }

  // The state with `pocket` at the back: at `next_position`, and the counter
  // advanced.
  pure def atBack(s: State, pocket: str): State = {
    ...s,
    pockets: s.pockets.setBy(pocket, p => { ...p, position: s.next_position }),
    next_position: s.next_position + 1,
  }

  // ---------------------------------------------------------------------------
  // Start
  // ---------------------------------------------------------------------------

  // A seed, until publish and the joins are modelled: every consumer joined,
  // and the pockets `a` and `b` queued with one queued record each, at the
  // positions two PublishIntoNewPocket publishes leave (a pocket at n, its
  // record at n + 1).
  pure val seed: State = {
    next_position: 4,
    consumers: consumerIds,
    pockets: Map(
      "a" -> { status: PocketQueued, position: 0 },
      "b" -> { status: PocketQueued, position: 2 }
    ),
    records: Map(
      ("a", "k0") -> { status: RecordQueued },
      ("b", "k0") -> { status: RecordQueued }
    ),
    leases: List(),
  }

  action init = all {
    state' = seed,
    fired' = Set(),
    last' = Init,
    answer' = NoAnswer,
    prev' = seed,
  }

  // A step no rule answers changes nothing.
  action unanswered = all {
    state' = state,
    fired' = Set(),
    answer' = NoAnswer,
  }

  // ---------------------------------------------------------------------------
  // Pull
  // ---------------------------------------------------------------------------

  pure def guard_PullClaimsFrontPocket(s: State, consumer: str, limit: int): bool = and {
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
  // instance that leaves neither `consumerIds` nor `pullLimits` empty: all three
  // arguments are chosen before either action, so an empty set leaves no step
  // at all. The lease is chosen from the list's indices and the one index past
  // its end, which stands for every lease never issued. `step` writes `last`
  // from the arguments it chose, and `prev`; no action writes either.
  action step = {
    nondet consumer = consumerIds.oneOf()
    nondet limit = pullLimits.oneOf()
    nondet lease = state.leases.indices().union(Set(state.leases.length())).oneOf()
    any {
      all { pull(consumer, limit), last' = Pull({ consumer: consumer, limit: limit }), prev' = state },
      all { release(consumer, lease), last' = Release({ consumer: consumer, lease: lease }), prev' = state },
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

  // for p in Pockets: p.position < queue.next_position
  val PocketPositionsBelowNext =
    state.pockets.keys().forall(p => state.pockets.get(p).position < state.next_position)

  // ---------------------------------------------------------------------------
  // Effects
  // ---------------------------------------------------------------------------

  // Each is the Allium's `ensures`, between `prev` and the state, written from
  // the Allium a second time and apart from the action, with its frame.

  val effect_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket) implies
    match last {
      | Pull(taken) => {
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
            state.consumers == prev.consumers,
            state.records == prev.records,
          })
        }
      | _ => false
    }

  val effect_PullFindsNoPocket = fired.contains(PullFindsNoPocket) implies
    match last {
      | Pull(taken) => and {
          // ensures: NoPocketAvailable(consumer: consumer)
          answer == NoPocketAvailable({ consumer: taken.consumer }),
          // Frame: the rule writes nothing.
          state == prev,
        }
      | _ => false
    }

  val effect_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket) implies
    match last {
      | Release(taken) => and {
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
          state.consumers == prev.consumers,
          state.records == prev.records,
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
      | Init => false
      | Pull(p) => or {
          rule == PullClaimsFrontPocket and guard_PullClaimsFrontPocket(s, p.consumer, p.limit),
          rule == PullFindsNoPocket and guard_PullFindsNoPocket(s, p.consumer, p.limit),
        }
      | Release(r) =>
          rule == ReleaseRequeuesPocket and guard_ReleaseRequeuesPocket(s, r.consumer, r.lease)
    }

  // `fired` holds exactly the rules whose guard held, in `prev`, for the step
  // `last` names.
  val FiredMatchesGuards =
    fired == Set(PullClaimsFrontPocket, PullFindsNoPocket, ReleaseRequeuesPocket).filter(rule => answers(rule, prev, last))

  // A step no rule answers changes nothing and hands nothing back.
  val UnansweredStepChangesNothing =
    fired == Set() implies and { state == prev, answer == NoAnswer }

  // ActionsNameTheirLease, for a release: one that names a lease never issued,
  // or not active, or not the consumer's, is answered by no rule. Read from
  // `prev`, through no `guard_` definition.
  val ActionsNameTheirLease_release =
    match last {
      | Release(taken) => fired != Set() implies and {
          0 <= taken.lease,
          taken.lease < prev.leases.length(),
          prev.leases[taken.lease].status == LeaseActive,
          prev.leases[taken.lease].consumer == taken.consumer,
        }
      | _ => true
    }

  // ---------------------------------------------------------------------------
  // Witnesses
  // ---------------------------------------------------------------------------

  val witness_PullClaimsFrontPocket = fired.contains(PullClaimsFrontPocket)
  val witness_PullFindsNoPocket = fired.contains(PullFindsNoPocket)
  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)

  // A release that names an ended lease of the consumer's own, while the same
  // consumer holds the same pocket again under a later, active lease (one
  // granted after the lease named), and that no rule answered. Not a property:
  // a run shows it reached. It reads no guard.
  val staleReleaseRefused =
    match last {
      | Release(taken) => and {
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
  val Canary = last == Init
}

// The walk's domains and configuration (crates/libpachinko/tests/queue/walk.rs),
// for the constants the model has so far. Where a domain here is narrower than
// the walk's, "Not yet modelled" says so.
module pachinko_walk {
  import pachinko(
    consumerIds = Set("c0", "c1", "c2"),
    pullLimits = Set(-1, 0)
  ).*
}
